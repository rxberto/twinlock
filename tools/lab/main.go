// Command lab makes real TLS connections between two containers whose links
// are slowed down with Linux netem, and measures how long each one takes.
// Twinlock's simulator is checked against these measurements.
//
//	lab serve                 listen on one port per certificate setup
//	lab client ADDR REPS SPEC...   connect REPS times per SPEC, print JSON
//
// A SPEC is KEM:SIG:CHAIN:CLIENTCERT, for example x25519mlkem768:ml-dsa-65:short:no.
//
// Go has no ML-DSA yet, so post-quantum certificates are classical ECDSA
// certificates padded, with a private extension, to the size an ML-DSA
// certificate and signature would have (FIPS 204, table 2). The time a
// handshake takes over a slow link depends on the bytes sent, not on the
// microseconds spent signing; the CPU cost of ML-DSA is not measured here.
package main

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/asn1"
	"encoding/json"
	"fmt"
	"log"
	"math/big"
	"net"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync/atomic"
	"time"
)

// Public key and signature sizes in bytes: ECDSA P-256 (uncompressed point,
// DER signature) and ML-DSA (FIPS 204, table 2).
var sizes = map[string][2]int{
	"ecdsa-p256": {65, 72},
	"ml-dsa-44":  {1312, 2420},
	"ml-dsa-65":  {1952, 3309},
	"ml-dsa-87":  {2592, 4627},
}

var sigs = []string{"ecdsa-p256", "ml-dsa-44", "ml-dsa-65", "ml-dsa-87"}
var chains = []string{"short", "full"}
var clientCerts = []string{"no", "yes"}

// The example private enterprise number of RFC 5612, reserved for documentation.
var paddingOID = asn1.ObjectIdentifier{1, 3, 6, 1, 4, 1, 32473, 1}

const basePort = 8400

func port(sig, chain, cc string) int {
	return basePort + index(sigs, sig)*4 + index(chains, chain)*2 + index(clientCerts, cc)
}

func index(list []string, v string) int {
	for i, x := range list {
		if x == v {
			return i
		}
	}
	log.Fatalf("unknown value %q (expected one of %v)", v, list)
	return 0
}

// pad says how many bytes a certificate of this scheme carries beyond an ECDSA one.
func pad(sig string, extra int) int {
	s, e := sizes[sig], sizes["ecdsa-p256"]
	if sig == "ecdsa-p256" {
		return 0
	}
	return s[0] - e[0] + s[1] - e[1] + extra
}

func certificate(cn string, padding int, parent *x509.Certificate, parentKey *ecdsa.PrivateKey, ca bool) (*x509.Certificate, *ecdsa.PrivateKey, []byte) {
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	must(err)
	t := &x509.Certificate{
		SerialNumber:          big.NewInt(time.Now().UnixNano()),
		Subject:               pkix.Name{CommonName: cn},
		DNSNames:              []string{cn},
		NotBefore:             time.Now().Add(-time.Hour),
		NotAfter:              time.Now().Add(24 * time.Hour),
		BasicConstraintsValid: true,
		IsCA:                  ca,
		KeyUsage:              x509.KeyUsageDigitalSignature | x509.KeyUsageCertSign,
	}
	if padding > 0 {
		t.ExtraExtensions = []pkix.Extension{{Id: paddingOID, Value: make([]byte, padding)}}
	}
	if parent == nil {
		parent, parentKey = t, key
	}
	der, err := x509.CreateCertificate(rand.Reader, t, parent, &key.PublicKey, parentKey)
	must(err)
	c, err := x509.ParseCertificate(der)
	must(err)
	return c, key, der
}

// chain builds leaf plus one intermediate (short) or two (full); the leaf
// also carries the extra bytes of the post-quantum CertificateVerify.
func chain(sig, length string, cn string) tls.Certificate {
	root, rootKey, _ := certificate("root.example", 0, nil, nil, true)
	parent, parentKey := root, rootKey
	var ders [][]byte
	n := 1
	if length == "full" {
		n = 2
	}
	for i := 0; i < n; i++ {
		c, k, der := certificate(fmt.Sprintf("ca%d.example", i), pad(sig, 0), parent, parentKey, true)
		ders = append([][]byte{der}, ders...)
		parent, parentKey = c, k
	}
	cv := 0
	if sig != "ecdsa-p256" {
		cv = sizes[sig][1] - sizes["ecdsa-p256"][1]
	}
	_, key, der := certificate(cn, pad(sig, cv), parent, parentKey, false)
	return tls.Certificate{Certificate: append([][]byte{der}, ders...), PrivateKey: key}
}

func serve() {
	for _, sig := range sigs {
		for _, ch := range chains {
			for _, cc := range clientCerts {
				cfg := &tls.Config{
					MinVersion:   tls.VersionTLS13,
					Certificates: []tls.Certificate{chain(sig, ch, "server.example")},
				}
				if cc == "yes" {
					cfg.ClientAuth = tls.RequireAnyClientCert
				}
				l, err := tls.Listen("tcp", ":"+strconv.Itoa(port(sig, ch, cc)), cfg)
				must(err)
				go accept(l)
			}
		}
	}
	fmt.Println("ready")
	select {}
}

func accept(l net.Listener) {
	for {
		c, err := l.Accept()
		if err != nil {
			continue
		}
		go func(c net.Conn) {
			defer c.Close()
			_ = c.SetDeadline(time.Now().Add(60 * time.Second))
			b := make([]byte, 1)
			if _, err := c.Read(b); err == nil {
				_, _ = c.Write(b)
			}
		}(c)
	}
}

// counted counts the bytes TLS writes and reads on the TCP connection.
type counted struct {
	net.Conn
	in, out atomic.Int64
}

func (c *counted) Read(b []byte) (int, error) {
	n, err := c.Conn.Read(b)
	c.in.Add(int64(n))
	return n, err
}

func (c *counted) Write(b []byte) (int, error) {
	n, err := c.Conn.Write(b)
	c.out.Add(int64(n))
	return n, err
}

type Result struct {
	Spec      string    `json:"spec"`
	Times     []float64 `json:"times_ms"`
	Failures  int       `json:"failures"`
	BytesUp   int64     `json:"bytes_up"`
	BytesDown int64     `json:"bytes_down"`
	MedianMs  float64   `json:"median_ms"`
}

func client(addr string, reps int, specs []string) {
	var out []Result
	for _, spec := range specs {
		p := strings.Split(spec, ":")
		if len(p) != 4 {
			log.Fatalf("bad spec %q", spec)
		}
		kem, sig, ch, cc := p[0], p[1], p[2], p[3]
		cfg := &tls.Config{MinVersion: tls.VersionTLS13, InsecureSkipVerify: true, ServerName: "server.example"}
		switch kem {
		case "x25519":
			cfg.CurvePreferences = []tls.CurveID{tls.X25519}
		case "x25519mlkem768":
			cfg.CurvePreferences = []tls.CurveID{tls.X25519MLKEM768, tls.X25519}
		default:
			log.Fatalf("unknown kem %q", kem)
		}
		if cc == "yes" {
			cfg.Certificates = []tls.Certificate{chain(sig, "short", "client.example")}
			cfg.Certificates[0].Certificate = cfg.Certificates[0].Certificate[:1]
		}
		r := Result{Spec: spec}
		ips, err := net.LookupHost(addr)
		must(err)
		target := net.JoinHostPort(ips[0], strconv.Itoa(port(sig, ch, cc)))
		// One connection first, not counted: it pays for address resolution (ARP)
		// across the slowed-down link, which a real client has already done.
		_, _, _, _ = once(target, cfg)
		for i := 0; i < reps; i++ {
			ms, up, down, err := once(target, cfg)
			if err != nil {
				r.Failures++
				continue
			}
			r.Times = append(r.Times, ms)
			r.BytesUp, r.BytesDown = up, down
		}
		if len(r.Times) > 0 {
			s := append([]float64(nil), r.Times...)
			sort.Float64s(s)
			r.MedianMs = s[len(s)/2]
			if len(s)%2 == 0 {
				r.MedianMs = (s[len(s)/2-1] + s[len(s)/2]) / 2
			}
		}
		out = append(out, r)
	}
	must(json.NewEncoder(os.Stdout).Encode(out))
}

// once connects, finishes the handshake, sends one byte and waits for the
// answer: the time until the first answer arrives, as an application sees it.
func once(target string, cfg *tls.Config) (float64, int64, int64, error) {
	start := time.Now()
	raw, err := net.DialTimeout("tcp", target, 60*time.Second)
	if err != nil {
		return 0, 0, 0, err
	}
	c := &counted{Conn: raw}
	t := tls.Client(c, cfg.Clone())
	defer t.Close()
	_ = t.SetDeadline(time.Now().Add(60 * time.Second))
	if _, err := t.Write([]byte{1}); err != nil {
		return 0, 0, 0, err
	}
	b := make([]byte, 1)
	if _, err := t.Read(b); err != nil {
		return 0, 0, 0, err
	}
	ms := float64(time.Since(start).Microseconds()) / 1000
	return ms, c.out.Load(), c.in.Load(), nil
}

func must(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

func main() {
	if len(os.Args) >= 2 && os.Args[1] == "serve" {
		serve()
	}
	if len(os.Args) >= 5 && os.Args[1] == "client" {
		reps, err := strconv.Atoi(os.Args[3])
		must(err)
		client(os.Args[2], reps, os.Args[4:])
		return
	}
	log.Fatal("usage: lab serve | lab client ADDR REPS SPEC...")
}
