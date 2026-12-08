// Command testservers starts local TLS servers with known configurations for
// the probe tests, prints one JSON object describing them, and serves until
// its standard input closes.
//
// The expected results in that JSON come from each server's configuration
// (and Go's documented group order), never from Twinlock.
//
//	cd tools/testservers && go run .
package main

import (
	"crypto"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/rsa"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/json"
	"io"
	"log"
	"math/big"
	"net"
	"os"
	"time"
)

// Cert describes the certificate a server presents, as configured.
type Cert struct {
	KeyAlgorithm       string `json:"key_algorithm"`
	KeySize            int    `json:"key_size"`
	SignatureAlgorithm string `json:"signature_algorithm"`
	NotAfter           string `json:"not_after"`
	Expired            bool   `json:"expired"`
}

// Server is one listening server and what a correct probe must report.
type Server struct {
	Name        string  `json:"name"`
	Port        int     `json:"port"`
	Description string  `json:"description"`
	TLS13       *bool   `json:"tls13"`
	TLS12       *bool   `json:"tls12"`
	State       string  `json:"state"`
	Reason      string  `json:"reason"`
	Group       *string `json:"group"`
	PQSupported *bool   `json:"pq_supported"`
	Certificate *Cert   `json:"certificate"`
}

func boolp(b bool) *bool    { return &b }
func strp(s string) *string { return &s }
func must(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

var now = time.Now().UTC().Truncate(time.Second)

// certificate makes a self-signed certificate. Test only: throwaway keys.
func certificate(key crypto.Signer, notAfter time.Time) tls.Certificate {
	tmpl := &x509.Certificate{
		SerialNumber: big.NewInt(1),
		Subject:      pkix.Name{CommonName: "server.example"},
		DNSNames:     []string{"server.example"},
		NotBefore:    notAfter.AddDate(-1, 0, 0),
		NotAfter:     notAfter,
	}
	der, err := x509.CreateCertificate(rand.Reader, tmpl, tmpl, key.Public(), key)
	must(err)
	return tls.Certificate{Certificate: [][]byte{der}, PrivateKey: key}
}

func ecKey(c elliptic.Curve) crypto.Signer {
	k, err := ecdsa.GenerateKey(c, rand.Reader)
	must(err)
	return k
}

func rsaKey(bits int) crypto.Signer {
	k, err := rsa.GenerateKey(rand.Reader, bits)
	must(err)
	return k
}

func listen() net.Listener {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	must(err)
	return ln
}

func serveTLS(ln net.Listener, cfg *tls.Config) {
	for {
		raw, err := ln.Accept()
		if err != nil {
			return
		}
		go func() {
			defer raw.Close()
			_ = raw.SetDeadline(time.Now().Add(10 * time.Second))
			conn := tls.Server(raw, cfg)
			if conn.Handshake() == nil {
				_, _ = io.Copy(io.Discard, conn)
			}
		}()
	}
}

// serveSilent accepts connections, reads what comes and never answers.
func serveSilent(ln net.Listener) {
	for {
		raw, err := ln.Accept()
		if err != nil {
			return
		}
		go func() {
			defer raw.Close()
			_ = raw.SetDeadline(time.Now().Add(30 * time.Second))
			_, _ = io.Copy(io.Discard, raw)
		}()
	}
}

func main() {
	year := now.AddDate(1, 0, 0)
	expiredAt := time.Date(2020, 1, 1, 0, 0, 0, 0, time.UTC)
	var servers []Server
	add := func(s Server, cfg *tls.Config) {
		ln := listen()
		s.Port = ln.Addr().(*net.TCPAddr).Port
		if cfg == nil {
			go serveSilent(ln)
		} else {
			go serveTLS(ln, cfg)
		}
		servers = append(servers, s)
	}
	cert := func(alg string, size int, sig string, notAfter time.Time) *Cert {
		return &Cert{alg, size, sig, notAfter.Format(time.RFC3339), notAfter.Before(now)}
	}

	// Go's defaults: TLS 1.2 and 1.3, X25519MLKEM768 first in Go's fixed order.
	add(Server{Name: "pq_default", Description: "Go defaults: prefers X25519MLKEM768",
		TLS13: boolp(true), TLS12: boolp(true), State: "pq", Reason: "ok", Group: strp("X25519MLKEM768"),
		PQSupported: boolp(true), Certificate: cert("ecdsa", 256, "ecdsa-with-SHA256", year)},
		&tls.Config{Certificates: []tls.Certificate{certificate(ecKey(elliptic.P256()), year)}})

	// TLS 1.3 only, SecP256r1MLKEM768 or plain P-256 (Go's fixed order puts the
	// hybrid first), an RSA-3072 certificate.
	add(Server{Name: "pq_p256_only", Description: "TLS 1.3 only: SecP256r1MLKEM768, or secp256r1",
		TLS13: boolp(true), TLS12: boolp(false), State: "pq", Reason: "ok", Group: strp("SecP256r1MLKEM768"),
		PQSupported: boolp(true), Certificate: cert("rsa", 3072, "sha256WithRSAEncryption", year)},
		&tls.Config{Certificates: []tls.Certificate{certificate(rsaKey(3072), year)},
			MinVersion: tls.VersionTLS13, CurvePreferences: []tls.CurveID{tls.SecP256r1MLKEM768, tls.CurveP256}})

	// Classical only: x25519 and P-256.
	add(Server{Name: "classical", Description: "accepts only x25519 and secp256r1",
		TLS13: boolp(true), TLS12: boolp(true), State: "classical", Reason: "server", Group: strp("x25519"),
		PQSupported: boolp(false), Certificate: cert("rsa", 2048, "sha256WithRSAEncryption", year)},
		&tls.Config{Certificates: []tls.Certificate{certificate(rsaKey(2048), year)},
			CurvePreferences: []tls.CurveID{tls.X25519, tls.CurveP256}})

	// TLS 1.2 only: the curve comes in ServerKeyExchange; hybrids do not exist in 1.2.
	add(Server{Name: "tls12_only", Description: "stops at TLS 1.2",
		TLS13: boolp(false), TLS12: boolp(true), State: "classical", Reason: "old_protocol", Group: strp("x25519"),
		PQSupported: boolp(false), Certificate: cert("ecdsa", 256, "ecdsa-with-SHA256", year)},
		&tls.Config{Certificates: []tls.Certificate{certificate(ecKey(elliptic.P256()), year)},
			MaxVersion: tls.VersionTLS12})

	// Accepts the connection and never answers.
	add(Server{Name: "silent", Description: "accepts TCP and never answers",
		State: "unknown", Reason: "no_answer"}, nil)

	// Post-quantum key exchange, but the certificate expired in 2020.
	add(Server{Name: "expired_cert", Description: "Go defaults with a certificate that expired in 2020",
		TLS13: boolp(true), TLS12: boolp(true), State: "pq", Reason: "ok", Group: strp("X25519MLKEM768"),
		PQSupported: boolp(true), Certificate: cert("ecdsa", 384, "ecdsa-with-SHA384", expiredAt)},
		&tls.Config{Certificates: []tls.Certificate{certificate(ecKey(elliptic.P384()), expiredAt)}})

	must(json.NewEncoder(os.Stdout).Encode(map[string]any{"host": "127.0.0.1", "servers": servers}))
	_, _ = io.Copy(io.Discard, os.Stdin) // serve until the test closes our stdin
}
