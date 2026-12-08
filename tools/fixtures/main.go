// Command fixtures generates the synthetic captures used by Twinlock's sensor tests.
//
// Every connection is a real handshake made by another implementation (Go's
// crypto/tls, golang.org/x/crypto/ssh, quic-go) over local sockets. The bytes
// each side sent are recorded and wrapped in Ethernet/IP/TCP/UDP packets with
// documentation addresses, then written as pcap or pcapng.
//
// Next to each capture goes a JSON file with the expected result, taken from
// how the connection was configured and from what the Go stack itself reports
// (tls.ConnectionState), never from Twinlock's reader.
//
// Usage (from the repository root):
//
//	cd tools/fixtures && go run .   # writes ../../tests/scenarios/data and ../../examples
package main

import (
	"bytes"
	"context"
	"crypto/ecdh"
	"crypto/ecdsa"
	"crypto/ed25519"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/rsa"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"math/big"
	"net"
	"os"
	"path/filepath"
	"sort"
	"sync"
	"time"

	"github.com/quic-go/quic-go"
	"golang.org/x/crypto/ssh"
)

// ---------------------------------------------------------------------------
// Expected results

// Expected is one connection as Twinlock should report it.
type Expected struct {
	Client    string  `json:"client"`
	Server    string  `json:"server"`
	Port      int     `json:"port"`
	SNI       *string `json:"sni"`
	Protocol  string  `json:"protocol"`
	Version   *string `json:"version"`
	Group     *string `json:"group"`
	GroupCode *int    `json:"group_code"`
	State     string  `json:"state"`
	Reason    string  `json:"reason"`
	Resumed   bool    `json:"resumed"`
	ECH       bool    `json:"ech"`
	// Alert is the TLS alert the server sent instead of finishing the handshake.
	Alert *string `json:"alert"`
	// HelloSize and HelloPackets describe the client's first ClientHello over TCP:
	// its size as a handshake message and how many TCP segments carried it.
	HelloSize    *int    `json:"hello_size"`
	HelloPackets *int    `json:"hello_packets"`
	Hint         *string `json:"hint"`
}

// ianaAlertName holds the names of the IANA "TLS Alerts" registry for the
// alerts these fixtures make Go send.
var ianaAlertName = map[uint8]string{
	40: "handshake_failure",
	70: "protocol_version",
}

// alertFrom turns the error Go's client returns after a remote alert back
// into the alert's code, using Go's own text for every code.
func alertFrom(err error) string {
	for code := 0; code < 256; code++ {
		if err.Error() == "remote error: "+tls.AlertError(code).Error() {
			name, ok := ianaAlertName[uint8(code)]
			if !ok {
				log.Fatalf("alert %d has no IANA name in the table", code)
			}
			return name
		}
	}
	log.Fatalf("not a remote alert: %v", err)
	return ""
}

// CaseFile is written next to each capture.
type CaseFile struct {
	Capture     string     `json:"capture"`
	Description string     `json:"description"`
	Source      string     `json:"source"`
	Connections []Expected `json:"connections"`
}

func strp(s string) *string { return &s }
func intp(i int) *int       { return &i }

// IANA "TLS Supported Groups" names for the codes Go can negotiate.
var ianaGroupName = map[tls.CurveID]string{
	tls.CurveP256:          "secp256r1",
	tls.CurveP384:          "secp384r1",
	tls.CurveP521:          "secp521r1",
	tls.X25519:             "x25519",
	tls.X25519MLKEM768:     "X25519MLKEM768",
	tls.SecP256r1MLKEM768:  "SecP256r1MLKEM768",
	tls.SecP384r1MLKEM1024: "SecP384r1MLKEM1024",
}

func isPQ(id tls.CurveID) bool {
	return id == tls.X25519MLKEM768 || id == tls.SecP256r1MLKEM768 || id == tls.SecP384r1MLKEM1024
}

func tlsVersionName(v uint16) string {
	switch v {
	case tls.VersionTLS13:
		return "TLS 1.3"
	case tls.VersionTLS12:
		return "TLS 1.2"
	}
	log.Fatalf("unexpected TLS version %#x", v)
	return ""
}

// ---------------------------------------------------------------------------
// Recording connections

type chunk struct {
	fromClient bool
	data       []byte
}

type transcript struct {
	mu     sync.Mutex
	chunks []chunk
}

func (t *transcript) add(fromClient bool, b []byte) {
	if len(b) == 0 {
		return
	}
	t.mu.Lock()
	defer t.mu.Unlock()
	t.chunks = append(t.chunks, chunk{fromClient, bytes.Clone(b)})
}

// recConn records, on the client side, what the client writes and reads.
type recConn struct {
	net.Conn
	t *transcript
}

func (c recConn) Read(b []byte) (int, error) {
	n, err := c.Conn.Read(b)
	c.t.add(false, b[:n])
	return n, err
}

func (c recConn) Write(b []byte) (int, error) {
	c.t.add(true, b)
	return c.Conn.Write(b)
}

// recPacketConn records QUIC datagrams on the client side.
type recPacketConn struct {
	net.PacketConn
	t *transcript
}

func (c recPacketConn) ReadFrom(b []byte) (int, net.Addr, error) {
	n, addr, err := c.PacketConn.ReadFrom(b)
	c.t.add(false, b[:n])
	return n, addr, err
}

func (c recPacketConn) WriteTo(b []byte, addr net.Addr) (int, error) {
	c.t.add(true, b)
	return c.PacketConn.WriteTo(b, addr)
}

// ---------------------------------------------------------------------------
// Certificates and keys

func selfSigned(name string, useRSA bool) tls.Certificate {
	var key any
	var pub any
	if useRSA {
		k, err := rsa.GenerateKey(rand.Reader, 2048)
		must(err)
		key, pub = k, &k.PublicKey
	} else {
		k, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
		must(err)
		key, pub = k, &k.PublicKey
	}
	tmpl := &x509.Certificate{
		SerialNumber: big.NewInt(1),
		Subject:      pkix.Name{CommonName: name},
		DNSNames:     []string{name},
		NotBefore:    time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC),
		NotAfter:     time.Date(2036, 1, 1, 0, 0, 0, 0, time.UTC),
	}
	der, err := x509.CreateCertificate(rand.Reader, tmpl, tmpl, pub, key)
	must(err)
	return tls.Certificate{Certificate: [][]byte{der}, PrivateKey: key}
}

// echKeys builds an ECH configuration (draft-ietf-tls-esni, version 0xfe0d)
// with an X25519 HPKE key, AES-128-GCM and HKDF-SHA256.
func echKeys(publicName string) (configList []byte, key tls.EncryptedClientHelloKey) {
	priv, err := ecdh.X25519().GenerateKey(rand.Reader)
	must(err)
	var c bytes.Buffer
	c.WriteByte(7)                                      // config_id
	c.Write([]byte{0x00, 0x20})                         // DHKEM(X25519, HKDF-SHA256)
	putU16(&c, len(priv.PublicKey().Bytes()))           // public_key
	c.Write(priv.PublicKey().Bytes())                   //
	c.Write([]byte{0x00, 0x04, 0x00, 0x01, 0x00, 0x01}) // HKDF-SHA256, AES-128-GCM
	c.WriteByte(0)                                      // maximum_name_length
	c.WriteByte(byte(len(publicName)))                  // public_name
	c.WriteString(publicName)                           //
	c.Write([]byte{0x00, 0x00})                         // no extensions
	var cfg bytes.Buffer
	cfg.Write([]byte{0xfe, 0x0d})
	putU16(&cfg, c.Len())
	cfg.Write(c.Bytes())
	var list bytes.Buffer
	putU16(&list, cfg.Len())
	list.Write(cfg.Bytes())
	return list.Bytes(), tls.EncryptedClientHelloKey{Config: cfg.Bytes(), PrivateKey: priv.Bytes(), SendAsRetry: true}
}

func putU16(b *bytes.Buffer, v int) { b.Write([]byte{byte(v >> 8), byte(v)}) }

// ---------------------------------------------------------------------------
// Running real handshakes

type tlsRun struct {
	client, server *tls.Config
	sessions       int // number of connections, sharing one client session cache
}

type tlsResult struct {
	transcripts []*transcript
	states      []tls.ConnectionState
}

func runTLS(r tlsRun) tlsResult {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	must(err)
	defer ln.Close()
	go func() {
		for {
			raw, err := ln.Accept()
			if err != nil {
				return
			}
			go func() {
				defer raw.Close()
				conn := tls.Server(raw, r.server)
				if conn.Handshake() != nil {
					return
				}
				buf := make([]byte, 64)
				if _, err := conn.Read(buf); err == nil {
					_, _ = conn.Write([]byte("ok"))
				}
				_, _ = io.Copy(io.Discard, conn)
			}()
		}
	}()
	var out tlsResult
	if r.sessions == 0 {
		r.sessions = 1
	}
	for i := 0; i < r.sessions; i++ {
		raw, err := net.Dial("tcp", ln.Addr().String())
		must(err)
		t := &transcript{}
		conn := tls.Client(recConn{raw, t}, r.client)
		must(conn.Handshake())
		_, err = conn.Write([]byte("hello"))
		must(err)
		buf := make([]byte, 2)
		_, err = io.ReadFull(conn, buf)
		must(err)
		out.states = append(out.states, conn.ConnectionState())
		must(conn.Close())
		out.transcripts = append(out.transcripts, t)
	}
	return out
}

// runNoAnswer: the server accepts the TCP connection, reads the ClientHello
// and never answers.
func runNoAnswer(client *tls.Config) *transcript {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	must(err)
	defer ln.Close()
	go func() {
		raw, err := ln.Accept()
		if err != nil {
			return
		}
		defer raw.Close()
		_ = raw.SetReadDeadline(time.Now().Add(2 * time.Second))
		_, _ = io.Copy(io.Discard, raw)
	}()
	raw, err := net.Dial("tcp", ln.Addr().String())
	must(err)
	t := &transcript{}
	_ = raw.SetDeadline(time.Now().Add(300 * time.Millisecond))
	conn := tls.Client(recConn{raw, t}, client)
	if err := conn.Handshake(); err == nil {
		log.Fatal("handshake without an answer cannot succeed")
	}
	_ = raw.Close()
	return t
}

// runFailing: client and server share no way to agree, so the server answers
// the ClientHello with an alert. It returns the alert as Go's client read it.
func runFailing(client, server *tls.Config) (*transcript, string) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	must(err)
	defer ln.Close()
	go func() {
		raw, err := ln.Accept()
		if err != nil {
			return
		}
		defer raw.Close()
		if tls.Server(raw, server).Handshake() == nil {
			log.Fatal("the server was meant to refuse the handshake")
		}
	}()
	raw, err := net.Dial("tcp", ln.Addr().String())
	must(err)
	t := &transcript{}
	err = tls.Client(recConn{raw, t}, client).Handshake()
	if err == nil {
		log.Fatal("the handshake was meant to fail")
	}
	_ = raw.Close()
	return t, alertFrom(err)
}

func runSSH(clientKex, serverKex []string) *transcript {
	_, hostKey, err := ed25519.GenerateKey(rand.Reader)
	must(err)
	signer, err := ssh.NewSignerFromKey(hostKey)
	must(err)
	serverCfg := &ssh.ServerConfig{NoClientAuth: true, Config: ssh.Config{KeyExchanges: serverKex}}
	serverCfg.AddHostKey(signer)
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	must(err)
	defer ln.Close()
	go func() {
		raw, err := ln.Accept()
		if err != nil {
			return
		}
		defer raw.Close()
		conn, chans, reqs, err := ssh.NewServerConn(raw, serverCfg)
		if err != nil {
			return
		}
		go ssh.DiscardRequests(reqs)
		go func() {
			for c := range chans {
				_ = c.Reject(ssh.Prohibited, "test server")
			}
		}()
		_ = conn.Wait()
	}()
	raw, err := net.Dial("tcp", ln.Addr().String())
	must(err)
	t := &transcript{}
	clientCfg := &ssh.ClientConfig{
		User:            "test",
		HostKeyCallback: ssh.InsecureIgnoreHostKey(), // test only: throwaway host key
		Config:          ssh.Config{KeyExchanges: clientKex},
		ClientVersion:   "SSH-2.0-TwinlockFixtures",
	}
	conn, _, _, err := ssh.NewClientConn(recConn{raw, t}, "ssh.example:22", clientCfg)
	must(err)
	must(conn.Close())
	return t
}

func runQUIC(client *tls.Config, server *tls.Config) (*transcript, tls.ConnectionState) {
	ln, err := quic.ListenAddr("127.0.0.1:0", server, &quic.Config{})
	must(err)
	defer ln.Close()
	go func() {
		conn, err := ln.Accept(context.Background())
		if err != nil {
			return
		}
		<-conn.Context().Done()
	}()
	udp, err := net.ListenPacket("udp", "127.0.0.1:0")
	must(err)
	t := &transcript{}
	tr := &quic.Transport{Conn: recPacketConn{udp, t}}
	defer tr.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	conn, err := tr.Dial(ctx, ln.Addr(), client, &quic.Config{})
	must(err)
	state := conn.ConnectionState().TLS
	must(conn.CloseWithError(0, ""))
	time.Sleep(50 * time.Millisecond)
	return t, state
}

// ---------------------------------------------------------------------------
// Turning transcripts into packets

type endpoint struct {
	ip   net.IP
	port uint16
}

type packet struct {
	fromClient bool
	tcp        bool
	flags      uint8
	seq, ack   uint32
	payload    []byte
	isHandshk  bool // SYN, SYN-ACK or the ACK that completes the handshake
}

const (
	finF = 0x01
	synF = 0x02
	rstF = 0x04
	pshF = 0x08
	ackF = 0x10
)

type tcpOptions struct {
	isnClient, isnServer uint32
	mss                  int
}

func tcpPackets(t *transcript, o tcpOptions) []packet {
	if o.mss == 0 {
		o.mss = 1460
	}
	cSeq, sSeq := o.isnClient, o.isnServer
	ps := []packet{
		{fromClient: true, tcp: true, flags: synF, seq: cSeq, isHandshk: true},
		{fromClient: false, tcp: true, flags: synF | ackF, seq: sSeq, ack: cSeq + 1, isHandshk: true},
		{fromClient: true, tcp: true, flags: ackF, seq: cSeq + 1, ack: sSeq + 1, isHandshk: true},
	}
	cSeq++
	sSeq++
	for _, c := range t.chunks {
		for off := 0; off < len(c.data); off += o.mss {
			end := min(off+o.mss, len(c.data))
			seg := c.data[off:end]
			if c.fromClient {
				ps = append(ps, packet{fromClient: true, tcp: true, flags: pshF | ackF, seq: cSeq, ack: sSeq, payload: seg})
				cSeq += uint32(len(seg))
			} else {
				ps = append(ps, packet{fromClient: false, tcp: true, flags: pshF | ackF, seq: sSeq, ack: cSeq, payload: seg})
				sSeq += uint32(len(seg))
			}
		}
	}
	ps = append(ps,
		packet{fromClient: true, tcp: true, flags: finF | ackF, seq: cSeq, ack: sSeq},
		packet{fromClient: false, tcp: true, flags: finF | ackF, seq: sSeq, ack: cSeq + 1},
		packet{fromClient: true, tcp: true, flags: ackF, seq: cSeq + 1, ack: sSeq + 1},
	)
	return ps
}

func udpPackets(t *transcript) []packet {
	var ps []packet
	for _, c := range t.chunks {
		ps = append(ps, packet{fromClient: c.fromClient, payload: c.data})
	}
	return ps
}

// dropped: the TCP handshake completes, then a device on the path loses every
// segment the client sends. The server acknowledges nothing; the client sends
// everything once more and resets the connection.
func dropped(t *transcript, o tcpOptions) []packet {
	all := tcpPackets(t, o)
	var out, data []packet
	for _, p := range all {
		if p.isHandshk {
			out = append(out, p)
		} else if p.fromClient && len(p.payload) > 0 {
			data = append(data, p)
		}
	}
	out = append(out, data...)
	out = append(out, data...) // retransmission
	last := data[len(data)-1]
	end := last.seq + uint32(len(last.payload))
	return append(out, packet{fromClient: true, tcp: true, flags: rstF | ackF, seq: end, ack: last.ack})
}

// withoutServerData drops everything the server sent after the TCP handshake.
func withoutServerData(ps []packet) []packet {
	var out []packet
	for _, p := range ps {
		if !p.fromClient && !p.isHandshk {
			continue
		}
		out = append(out, p)
	}
	return out
}

// ---------------------------------------------------------------------------
// Link layers and capture formats

type linkType int

const (
	linkEthernet linkType = 1
	linkNull     linkType = 0
	linkRaw      linkType = 101
	linkLoop     linkType = 108
	linkSLL      linkType = 113
	linkSLL2     linkType = 276
)

type framing struct {
	link  linkType
	vlans []uint16 // outermost first; two tags = QinQ (0x88a8 then 0x8100)
}

type flow struct {
	client, server endpoint
	framing        framing
}

func checksum(data []byte) uint16 {
	var sum uint32
	for i := 0; i+1 < len(data); i += 2 {
		sum += uint32(data[i])<<8 | uint32(data[i+1])
	}
	if len(data)%2 == 1 {
		sum += uint32(data[len(data)-1]) << 8
	}
	for sum>>16 != 0 {
		sum = sum&0xffff + sum>>16
	}
	return ^uint16(sum)
}

func transportBytes(p packet, src, dst endpoint) []byte {
	var hdr []byte
	if p.tcp {
		hdr = make([]byte, 20)
		binary.BigEndian.PutUint16(hdr[0:], src.port)
		binary.BigEndian.PutUint16(hdr[2:], dst.port)
		binary.BigEndian.PutUint32(hdr[4:], p.seq)
		binary.BigEndian.PutUint32(hdr[8:], p.ack)
		hdr[12] = 5 << 4
		hdr[13] = p.flags
		binary.BigEndian.PutUint16(hdr[14:], 65535)
	} else {
		hdr = make([]byte, 8)
		binary.BigEndian.PutUint16(hdr[0:], src.port)
		binary.BigEndian.PutUint16(hdr[2:], dst.port)
		binary.BigEndian.PutUint16(hdr[4:], uint16(8+len(p.payload)))
	}
	seg := append(hdr, p.payload...)
	// Pseudo-header checksum.
	var pseudo []byte
	proto := byte(17)
	if p.tcp {
		proto = 6
	}
	if v4 := src.ip.To4(); v4 != nil {
		pseudo = append(append(append([]byte{}, v4...), dst.ip.To4()...), 0, proto, byte(len(seg)>>8), byte(len(seg)))
	} else {
		pseudo = append(append([]byte{}, src.ip.To16()...), dst.ip.To16()...)
		pseudo = append(pseudo, byte(len(seg)>>24), byte(len(seg)>>16), byte(len(seg)>>8), byte(len(seg)), 0, 0, 0, proto)
	}
	sum := checksum(append(pseudo, seg...))
	if p.tcp {
		binary.BigEndian.PutUint16(seg[16:], sum)
	} else {
		binary.BigEndian.PutUint16(seg[6:], sum)
	}
	return seg
}

func ipBytes(p packet, src, dst endpoint, id uint16) []byte {
	seg := transportBytes(p, src, dst)
	proto := byte(17)
	if p.tcp {
		proto = 6
	}
	if v4 := src.ip.To4(); v4 != nil {
		h := make([]byte, 20)
		h[0] = 0x45
		binary.BigEndian.PutUint16(h[2:], uint16(20+len(seg)))
		binary.BigEndian.PutUint16(h[4:], id)
		h[6] = 0x40 // don't fragment
		h[8] = 64
		h[9] = proto
		copy(h[12:], v4)
		copy(h[16:], dst.ip.To4())
		binary.BigEndian.PutUint16(h[10:], checksum(h))
		return append(h, seg...)
	}
	h := make([]byte, 40)
	h[0] = 0x60
	binary.BigEndian.PutUint16(h[4:], uint16(len(seg)))
	h[6] = proto
	h[7] = 64
	copy(h[8:], src.ip.To16())
	copy(h[24:], dst.ip.To16())
	return append(h, seg...)
}

var (
	macClient = []byte{0x02, 0x00, 0x00, 0x00, 0x00, 0x01}
	macServer = []byte{0x02, 0x00, 0x00, 0x00, 0x00, 0x02}
)

func frame(f framing, ip []byte, fromClient bool) []byte {
	v6 := ip[0]>>4 == 6
	etherType := uint16(0x0800)
	if v6 {
		etherType = 0x86dd
	}
	switch f.link {
	case linkEthernet:
		src, dst := macClient, macServer
		if !fromClient {
			src, dst = macServer, macClient
		}
		b := append(append([]byte{}, dst...), src...)
		for i, vid := range f.vlans {
			tpid := uint16(0x8100)
			if i == 0 && len(f.vlans) > 1 {
				tpid = 0x88a8
			}
			b = binary.BigEndian.AppendUint16(b, tpid)
			b = binary.BigEndian.AppendUint16(b, vid)
		}
		b = binary.BigEndian.AppendUint16(b, etherType)
		return append(b, ip...)
	case linkNull: // host byte order of the capturing machine: little-endian macOS
		af := uint32(2)
		if v6 {
			af = 30
		}
		return append(binary.LittleEndian.AppendUint32(nil, af), ip...)
	case linkLoop: // always network byte order
		af := uint32(2)
		if v6 {
			af = 30
		}
		return append(binary.BigEndian.AppendUint32(nil, af), ip...)
	case linkRaw:
		return ip
	case linkSLL:
		pktType := uint16(0) // to us
		if fromClient {
			pktType = 4 // outgoing
		}
		b := binary.BigEndian.AppendUint16(nil, pktType)
		b = binary.BigEndian.AppendUint16(b, 1) // ARPHRD_ETHER
		b = binary.BigEndian.AppendUint16(b, 6)
		b = append(b, macClient...)
		b = append(b, 0, 0)
		b = binary.BigEndian.AppendUint16(b, etherType)
		return append(b, ip...)
	case linkSLL2:
		b := binary.BigEndian.AppendUint16(nil, etherType)
		b = append(b, 0, 0)                     // reserved
		b = binary.BigEndian.AppendUint32(b, 2) // interface index
		b = binary.BigEndian.AppendUint16(b, 1) // ARPHRD_ETHER
		pktType := byte(0)
		if fromClient {
			pktType = 4
		}
		b = append(b, pktType, 6)
		b = append(b, macClient...)
		b = append(b, 0, 0)
		return append(b, ip...)
	}
	log.Fatalf("unknown link type %d", f.link)
	return nil
}

type record struct {
	ts   time.Time
	data []byte
}

func render(fl flow, ps []packet, start time.Time, id *uint16) []record {
	var out []record
	for i, p := range ps {
		src, dst := fl.client, fl.server
		if !p.fromClient {
			src, dst = fl.server, fl.client
		}
		*id++
		ip := ipBytes(p, src, dst, *id)
		out = append(out, record{start.Add(time.Duration(i) * 1500 * time.Microsecond), frame(fl.framing, ip, p.fromClient)})
	}
	return out
}

type format struct {
	pcapng    bool
	nano      bool
	bigEndian bool
}

func encodeCapture(f format, link linkType, recs []record) []byte {
	var order binary.ByteOrder = binary.LittleEndian
	if f.bigEndian {
		order = binary.BigEndian
	}
	var b bytes.Buffer
	w32 := func(v uint32) { _ = binary.Write(&b, order, v) }
	w16 := func(v uint16) { _ = binary.Write(&b, order, v) }
	if !f.pcapng {
		magic := uint32(0xa1b2c3d4)
		if f.nano {
			magic = 0xa1b23c4d
		}
		w32(magic)
		w16(2)
		w16(4)
		w32(0)
		w32(0)
		w32(262144)
		w32(uint32(link))
		for _, r := range recs {
			w32(uint32(r.ts.Unix()))
			if f.nano {
				w32(uint32(r.ts.Nanosecond()))
			} else {
				w32(uint32(r.ts.Nanosecond() / 1000))
			}
			w32(uint32(len(r.data)))
			w32(uint32(len(r.data)))
			b.Write(r.data)
		}
		return b.Bytes()
	}
	block := func(kind uint32, body []byte) {
		for len(body)%4 != 0 {
			body = append(body, 0)
		}
		w32(kind)
		w32(uint32(12 + len(body)))
		b.Write(body)
		w32(uint32(12 + len(body)))
	}
	var shb bytes.Buffer
	_ = binary.Write(&shb, order, uint32(0x1a2b3c4d))
	_ = binary.Write(&shb, order, uint16(1))
	_ = binary.Write(&shb, order, uint16(0))
	_ = binary.Write(&shb, order, int64(-1))
	block(0x0a0d0d0a, shb.Bytes())
	var idb bytes.Buffer
	_ = binary.Write(&idb, order, uint16(link))
	_ = binary.Write(&idb, order, uint16(0))
	_ = binary.Write(&idb, order, uint32(262144))
	if f.nano { // if_tsresol = 9 (nanoseconds)
		_ = binary.Write(&idb, order, uint16(9))
		_ = binary.Write(&idb, order, uint16(1))
		idb.Write([]byte{9, 0, 0, 0})
	}
	_ = binary.Write(&idb, order, uint32(0)) // opt_endofopt
	block(1, idb.Bytes())
	for _, r := range recs {
		var ts uint64
		if f.nano {
			ts = uint64(r.ts.UnixNano())
		} else {
			ts = uint64(r.ts.UnixMicro())
		}
		var epb bytes.Buffer
		_ = binary.Write(&epb, order, uint32(0))
		_ = binary.Write(&epb, order, uint32(ts>>32))
		_ = binary.Write(&epb, order, uint32(ts))
		_ = binary.Write(&epb, order, uint32(len(r.data)))
		_ = binary.Write(&epb, order, uint32(len(r.data)))
		epb.Write(r.data)
		for epb.Len()%4 != 0 {
			epb.WriteByte(0)
		}
		block(6, epb.Bytes())
	}
	return b.Bytes()
}

// ---------------------------------------------------------------------------
// Cases

var start = time.Date(2026, 12, 1, 9, 0, 0, 0, time.UTC)

type conn struct {
	flow     flow
	packets  []packet
	expected Expected
}

type fixture struct {
	name        string
	description string
	format      format
	conns       []conn
	truncateAt  int // if > 0: keep only this many bytes of the encoded capture
	shuffleSeed int64
	example     bool // written to the examples folder instead of the scenarios
	// serverRemoved: a noanswer_ copy, where the generator dropped every server packet
	serverRemoved bool
}

var (
	outDir      = flag.String("out", "../../tests/scenarios/data", "where to write the test scenarios")
	examplesDir = flag.String("examples", "../../examples", "where to write the example office capture")
	ipv4C       = net.ParseIP("192.0.2.10")
	ipv4S       = net.ParseIP("198.51.100.20")
	ipv6C       = net.ParseIP("2001:db8::10")
	ipv6S       = net.ParseIP("2001:db8:1::20")
)

func ethernetFlow(client, server net.IP, cport, sport uint16) flow {
	return flow{endpoint{client, cport}, endpoint{server, sport}, framing{link: linkEthernet}}
}

func expectTLS(fl flow, sni string, st tls.ConnectionState, offeredPQ bool) Expected {
	e := Expected{
		Client: fl.client.ip.String(), Server: fl.server.ip.String(), Port: int(fl.server.port),
		Protocol: "tls", Version: strp(tlsVersionName(st.Version)), Resumed: st.DidResume, ECH: false,
	}
	if sni != "" {
		e.SNI = strp(sni)
	}
	if st.CurveID != 0 {
		e.Group = strp(ianaGroupName[st.CurveID])
		e.GroupCode = intp(int(st.CurveID))
	}
	switch {
	case st.Version < tls.VersionTLS13:
		e.State, e.Reason = "classical", "old_protocol"
	case isPQ(st.CurveID):
		e.State, e.Reason = "pq", "ok"
	case offeredPQ:
		e.State, e.Reason = "classical", "server"
	default:
		e.State, e.Reason = "classical", "client"
	}
	return e
}

// noAnswer is what Twinlock must say once the server's packets are gone.
func noAnswer(e Expected) Expected {
	e.Version, e.Group, e.GroupCode, e.Resumed, e.Alert, e.Hint = nil, nil, nil, false, nil, nil
	e.State, e.Reason = "unknown", "no_answer"
	return e
}

func baseServer(name string) *tls.Config {
	return &tls.Config{Certificates: []tls.Certificate{selfSigned(name, false)}}
}

func baseClient(sni string) *tls.Config {
	// Test only: the certificates are throwaway, self-signed ones.
	return &tls.Config{ServerName: sni, InsecureSkipVerify: true} //nolint:gosec
}

func offersPQ(c *tls.Config) bool {
	if len(c.CurvePreferences) == 0 {
		return true // Go's default list starts with X25519MLKEM768
	}
	for _, id := range c.CurvePreferences {
		if isPQ(id) {
			return true
		}
	}
	return false
}

// tlsCase runs one handshake and returns the connection and its expectation.
func tlsCase(fl flow, client, server *tls.Config, o tcpOptions) conn {
	res := runTLS(tlsRun{client: client, server: server})
	sni := client.ServerName
	return conn{fl, tcpPackets(res.transcripts[0], o), expectTLS(fl, sni, res.states[0], offersPQ(client))}
}

func hrrCheck(c conn, want bool, st tls.ConnectionState) {
	if st.HelloRetryRequest != want {
		log.Fatalf("HelloRetryRequest = %v, want %v", st.HelloRetryRequest, want)
	}
}

func buildFixtures() []fixture {
	var fx []fixture
	flowTLS := ethernetFlow(ipv4C, ipv4S, 50001, 443)
	add := func(f fixture) { fx = append(fx, f) }

	// 1. Hybrid accepted (Go defaults on both sides).
	hybrid := tlsCase(flowTLS, baseClient("hybrid.example"), baseServer("hybrid.example"), tcpOptions{isnClient: 1000, isnServer: 5000})
	add(fixture{name: "tls13_hybrid", description: "TLS 1.3, both sides on Go defaults: X25519MLKEM768 negotiated.",
		format: format{pcapng: true}, conns: []conn{hybrid}})

	// 2. Server refuses the hybrid.
	srv := baseServer("refuses.example")
	srv.CurvePreferences = []tls.CurveID{tls.X25519}
	add(fixture{name: "tls13_server_refuses", description: "Client offers X25519MLKEM768; server only accepts x25519.",
		conns: []conn{tlsCase(flowTLS, baseClient("refuses.example"), srv, tcpOptions{isnClient: 7, isnServer: 9})}})

	// 3. Client does not offer it.
	cl := baseClient("classic-client.example")
	cl.CurvePreferences = []tls.CurveID{tls.X25519, tls.CurveP256}
	add(fixture{name: "tls13_client_classical", description: "Client offers only x25519 and secp256r1.",
		format: format{nano: true}, conns: []conn{tlsCase(flowTLS, cl, baseServer("classic-client.example"), tcpOptions{isnClient: 100, isnServer: 200})}})

	// 4. HelloRetryRequest that ends in the hybrid.
	cl = baseClient("hrr-pq.example")
	cl.CurvePreferences = []tls.CurveID{tls.X25519MLKEM768, tls.SecP256r1MLKEM768}
	srv = baseServer("hrr-pq.example")
	srv.CurvePreferences = []tls.CurveID{tls.SecP256r1MLKEM768}
	res := runTLS(tlsRun{client: cl, server: srv})
	c := conn{flowTLS, tcpPackets(res.transcripts[0], tcpOptions{isnClient: 11, isnServer: 22}), expectTLS(flowTLS, "hrr-pq.example", res.states[0], true)}
	hrrCheck(c, true, res.states[0])
	add(fixture{name: "tls13_hrr_pq", description: "Key share only for X25519MLKEM768; the server asks again (HelloRetryRequest) for SecP256r1MLKEM768.",
		conns: []conn{c}})

	// 5. HelloRetryRequest that ends classical.
	cl = baseClient("hrr-classical.example")
	cl.CurvePreferences = []tls.CurveID{tls.X25519MLKEM768, tls.CurveP256}
	srv = baseServer("hrr-classical.example")
	srv.CurvePreferences = []tls.CurveID{tls.CurveP256}
	res = runTLS(tlsRun{client: cl, server: srv})
	c = conn{flowTLS, tcpPackets(res.transcripts[0], tcpOptions{isnClient: 33, isnServer: 44}), expectTLS(flowTLS, "hrr-classical.example", res.states[0], true)}
	hrrCheck(c, true, res.states[0])
	add(fixture{name: "tls13_hrr_classical", description: "Client offers X25519MLKEM768; the server asks again (HelloRetryRequest) for secp256r1.",
		format: format{bigEndian: true}, conns: []conn{c}})

	// 6. TLS 1.2 with ECDHE.
	cl = baseClient("tls12-ecdhe.example")
	cl.MaxVersion = tls.VersionTLS12
	srv = baseServer("tls12-ecdhe.example")
	srv.CipherSuites = []uint16{tls.TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256}
	add(fixture{name: "tls12_ecdhe", description: "TLS 1.2 with ECDHE: the curve travels in ServerKeyExchange.",
		conns: []conn{tlsCase(flowTLS, cl, srv, tcpOptions{isnClient: 55, isnServer: 66})}})

	// 7. TLS 1.2 with RSA key exchange.
	cl = baseClient("tls12-rsa.example")
	cl.MaxVersion = tls.VersionTLS12
	cl.CipherSuites = []uint16{tls.TLS_RSA_WITH_AES_128_GCM_SHA256}
	srv = &tls.Config{Certificates: []tls.Certificate{selfSigned("tls12-rsa.example", true)},
		CipherSuites: []uint16{tls.TLS_RSA_WITH_AES_128_GCM_SHA256}}
	add(fixture{name: "tls12_rsa", description: "TLS 1.2 with RSA key exchange: no group at all.",
		conns: []conn{tlsCase(flowTLS, cl, srv, tcpOptions{isnClient: 77, isnServer: 88})}})

	// 8. TLS 1.3 resumption: two connections, the second resumes with a fresh key share.
	cl = baseClient("resume.example")
	cl.ClientSessionCache = tls.NewLRUClientSessionCache(4)
	res = runTLS(tlsRun{client: cl, server: baseServer("resume.example"), sessions: 2})
	if !res.states[1].DidResume {
		log.Fatal("second connection did not resume")
	}
	fl2 := ethernetFlow(ipv4C, ipv4S, 50002, 443)
	add(fixture{name: "tls13_resumed", description: "Two connections; the second resumes the first session (PSK with a new X25519MLKEM768 key share).",
		format: format{pcapng: true, nano: true}, conns: []conn{
			{flowTLS, tcpPackets(res.transcripts[0], tcpOptions{isnClient: 1, isnServer: 2}), expectTLS(flowTLS, "resume.example", res.states[0], true)},
			{fl2, tcpPackets(res.transcripts[1], tcpOptions{isnClient: 3, isnServer: 4}), expectTLS(fl2, "resume.example", res.states[1], true)},
		}})

	// 9. TLS 1.2 resumption (abbreviated handshake, no ServerKeyExchange).
	cl = baseClient("resume12.example")
	cl.MaxVersion = tls.VersionTLS12
	cl.ClientSessionCache = tls.NewLRUClientSessionCache(4)
	res = runTLS(tlsRun{client: cl, server: baseServer("resume12.example"), sessions: 2})
	if !res.states[1].DidResume {
		log.Fatal("second TLS 1.2 connection did not resume")
	}
	e2 := expectTLS(fl2, "resume12.example", res.states[1], true)
	e2.Group, e2.GroupCode = nil, nil // not visible on the wire in an abbreviated handshake
	add(fixture{name: "tls12_resumed", description: "TLS 1.2: the second connection resumes, so no ServerKeyExchange is sent.",
		conns: []conn{
			{flowTLS, tcpPackets(res.transcripts[0], tcpOptions{isnClient: 5, isnServer: 6}), expectTLS(flowTLS, "resume12.example", res.states[0], true)},
			{fl2, tcpPackets(res.transcripts[1], tcpOptions{isnClient: 7, isnServer: 8}), e2},
		}})

	// 10. No answer from the server.
	tr := runNoAnswer(baseClient("silent.example"))
	silent := Expected{Client: ipv4C.String(), Server: ipv4S.String(), Port: 443, SNI: strp("silent.example"), Protocol: "tls", State: "unknown", Reason: "no_answer"}
	add(fixture{name: "tls_no_answer", description: "The server accepts TCP, reads the ClientHello and never answers.",
		conns: []conn{{flowTLS, tcpPackets(tr, tcpOptions{isnClient: 9, isnServer: 10}), silent}}})

	// 10b. Handshakes that fail: the server answers with an alert.
	cl = baseClient("pq-only.example")
	cl.CurvePreferences = []tls.CurveID{tls.X25519MLKEM768}
	srv = baseServer("pq-only.example")
	srv.CurvePreferences = []tls.CurveID{tls.X25519, tls.CurveP256}
	tr, alert := runFailing(cl, srv)
	add(fixture{name: "tls_failed_no_common_group", description: "Client offers only X25519MLKEM768; the server knows no post-quantum group and refuses with an alert.",
		conns: []conn{{flowTLS, tcpPackets(tr, tcpOptions{isnClient: 31, isnServer: 32}), Expected{
			Client: ipv4C.String(), Server: ipv4S.String(), Port: 443, SNI: strp("pq-only.example"), Protocol: "tls",
			State: "unknown", Reason: "failed", Alert: strp(alert), Hint: strp("pq_only")}}}})
	cl = baseClient("old-server.example")
	cl.MinVersion = tls.VersionTLS13
	srv = baseServer("old-server.example")
	srv.MaxVersion = tls.VersionTLS12
	tr, alert = runFailing(cl, srv)
	add(fixture{name: "tls_failed_version", description: "Client accepts only TLS 1.3; the server stops at TLS 1.2 and refuses with an alert.",
		conns: []conn{{flowTLS, tcpPackets(tr, tcpOptions{isnClient: 41, isnServer: 42}), Expected{
			Client: ipv4C.String(), Server: ipv4S.String(), Port: 443, SNI: strp("old-server.example"), Protocol: "tls",
			State: "unknown", Reason: "failed", Alert: strp(alert)}}}})
	// 10c. A device on the path drops what does not fit in one packet: the
	// post-quantum offer needs two segments and gets no answer; a classical
	// offer to the same kind of device fits in one.
	// The device drops the segments, so the server never acknowledges them;
	// the client sends them again and gives up.
	tr = runNoAnswer(baseClient("big-hello.example"))
	add(fixture{name: "tls_large_hello_dropped", description: "Post-quantum ClientHello split over two TCP segments, never acknowledged; the client retries and gives up.",
		conns: []conn{{flowTLS, dropped(tr, tcpOptions{isnClient: 51, isnServer: 52}), Expected{
			Client: ipv4C.String(), Server: ipv4S.String(), Port: 443, SNI: strp("big-hello.example"), Protocol: "tls",
			State: "unknown", Reason: "no_answer", Hint: strp("large_hello")}}}})
	cl = baseClient("small-hello.example")
	cl.CurvePreferences = []tls.CurveID{tls.X25519}
	tr = runNoAnswer(cl)
	add(fixture{name: "tls_small_hello_dropped", description: "Classical ClientHello in one TCP segment, never acknowledged either: no size hint.",
		conns: []conn{{flowTLS, dropped(tr, tcpOptions{isnClient: 61, isnServer: 62}), Expected{
			Client: ipv4C.String(), Server: ipv4S.String(), Port: 443, SNI: strp("small-hello.example"), Protocol: "tls",
			State: "unknown", Reason: "no_answer"}}}})

	// 11-14. Transport trouble, all on the hybrid handshake split into small segments.
	small := tcpOptions{isnClient: 4242, isnServer: 8484, mss: 536}
	hyb := runTLS(tlsRun{client: baseClient("transport.example"), server: baseServer("transport.example")})
	hybExp := expectTLS(flowTLS, "transport.example", hyb.states[0], true)
	add(fixture{name: "tcp_out_of_order", description: "Hybrid handshake in 536-byte segments, delivered out of order.",
		conns: []conn{{flowTLS, tcpPackets(hyb.transcripts[0], small), hybExp}}, shuffleSeed: 7})
	dup := tcpPackets(hyb.transcripts[0], small)
	var dups []packet
	for i, p := range dup {
		dups = append(dups, p)
		if len(p.payload) > 0 && i%2 == 0 {
			dups = append(dups, p) // retransmission
		}
	}
	add(fixture{name: "tcp_duplicates", description: "Hybrid handshake with retransmitted segments.",
		conns: []conn{{flowTLS, dups, hybExp}}})
	wrap := tcpOptions{isnClient: 0xffffff00, isnServer: 0xfffffe00, mss: 536}
	add(fixture{name: "tcp_seq_wraparound", description: "Hybrid handshake whose sequence numbers wrap around 2^32.",
		conns: []conn{{flowTLS, tcpPackets(hyb.transcripts[0], wrap), hybExp}}})
	// Gap: the first server segment (the ServerHello) is lost.
	gapped := tcpPackets(hyb.transcripts[0], small)
	for i, p := range gapped {
		if !p.fromClient && len(p.payload) > 0 {
			gapped = append(gapped[:i:i], gapped[i+1:]...)
			break
		}
	}
	add(fixture{name: "tcp_gap_serverhello", description: "The segment carrying the ServerHello is missing; later server segments are there.",
		conns: []conn{{flowTLS, gapped, noAnswer(hybExp)}}})
	// Capture starts in the middle: no TCP handshake and no ClientHello.
	mid := tcpPackets(hyb.transcripts[0], small)
	var midPs []packet
	seenServer := false
	for _, p := range mid {
		if !p.fromClient && len(p.payload) > 0 {
			seenServer = true
		}
		if seenServer {
			midPs = append(midPs, p)
		}
	}
	midExp := hybExp
	midExp.SNI = nil
	add(fixture{name: "tcp_midstream", description: "Capture starts at the ServerHello: no SYN and no ClientHello.",
		conns: []conn{{flowTLS, midPs, midExp}}})
	// Truncated capture: the file ends in the middle of the ServerHello packet.
	add(fixture{name: "capture_truncated", description: "The capture file is cut inside the packet that carries the ServerHello.",
		conns: []conn{{flowTLS, tcpPackets(hyb.transcripts[0], small), noAnswer(hybExp)}}, truncateAt: -1})

	// 15. Port reuse: same 4-tuple, first classical then hybrid.
	srv = baseServer("reuse.example")
	srv.CurvePreferences = []tls.CurveID{tls.X25519}
	first := tlsCase(flowTLS, baseClient("reuse.example"), srv, tcpOptions{isnClient: 100, isnServer: 200})
	second := tlsCase(flowTLS, baseClient("reuse.example"), baseServer("reuse.example"), tcpOptions{isnClient: 900000, isnServer: 800000})
	add(fixture{name: "tcp_port_reuse", description: "Two connections on the same addresses and ports, one after the other.",
		conns: []conn{first, second}})

	// 15b. Port reuse where the new connection's SYN was not captured: only
	// its SYN-ACK says a new connection began. The first one got no answer.
	silentPs := withoutServerData(tcpPackets(runNoAnswer(baseClient("silent.example")), tcpOptions{isnClient: 100, isnServer: 200}))
	var noSyn []packet
	for _, p := range tcpPackets(hyb.transcripts[0], tcpOptions{isnClient: 7000000, isnServer: 900000}) {
		if !(p.fromClient && p.flags&synF != 0) {
			noSyn = append(noSyn, p)
		}
	}
	add(fixture{name: "tcp_reuse_without_syn", description: "Same ports reused; the second connection's SYN is missing, its SYN-ACK is there.",
		conns: []conn{
			{flowTLS, silentPs, Expected{Client: ipv4C.String(), Server: ipv4S.String(), Port: 443, SNI: strp("silent.example"),
				Protocol: "tls", State: "unknown", Reason: "no_answer", Hint: strp("large_hello")}},
			{flowTLS, noSyn, hybExp},
		}})

	// 15c. Same ports, a SYN-ACK that answers a different SYN: two connections.
	var first1 []packet
	for _, p := range tcpPackets(runNoAnswer(baseClient("one.example")), tcpOptions{isnClient: 1000, isnServer: 2000}) {
		if p.fromClient && p.flags&finF == 0 && (p.flags&synF != 0 || len(p.payload) > 0) {
			first1 = append(first1, p) // the client's SYN and data; the server never answered
		}
	}
	cl = baseClient("two.example")
	cl.CurvePreferences = []tls.CurveID{tls.X25519}
	two := tlsCase(flowTLS, cl, baseServer("two.example"), tcpOptions{isnClient: 555555, isnServer: 777777})
	var second2 []packet
	for _, p := range two.packets {
		if !(p.fromClient && p.flags&synF != 0) {
			second2 = append(second2, p)
		}
	}
	add(fixture{name: "tcp_synack_other_syn", description: "A SYN with no answer, then on the same ports a SYN-ACK for another SYN: two connections.",
		conns: []conn{
			{flowTLS, first1, Expected{Client: ipv4C.String(), Server: ipv4S.String(), Port: 443, SNI: strp("one.example"),
				Protocol: "tls", State: "unknown", Reason: "no_answer"}}, // the client never gave up: no hint
			{flowTLS, second2, two.expected},
		}})

	// 16-22. Link layers and IP versions, all carrying the hybrid handshake.
	linkCases := []struct {
		name, desc string
		f          framing
		fmtx       format
		v6         bool
	}{
		{"link_ipv6", "Hybrid handshake over IPv6.", framing{link: linkEthernet}, format{pcapng: true}, true},
		{"link_vlan", "Hybrid handshake inside an 802.1Q VLAN tag.", framing{link: linkEthernet, vlans: []uint16{42}}, format{}, false},
		{"link_qinq", "Hybrid handshake inside two VLAN tags (802.1ad QinQ).", framing{link: linkEthernet, vlans: []uint16{100, 42}}, format{pcapng: true}, false},
		{"link_raw_ip", "Hybrid handshake captured as raw IP (no link header).", framing{link: linkRaw}, format{}, false},
		{"link_null_macos", "Hybrid handshake on the macOS loopback (DLT_NULL, IPv6).", framing{link: linkNull}, format{pcapng: true}, true},
		{"link_loop", "Hybrid handshake on an OpenBSD-style loopback (DLT_LOOP).", framing{link: linkLoop}, format{}, false},
		{"link_sll", "Hybrid handshake from Linux \"any\" interface (SLL).", framing{link: linkSLL}, format{nano: true}, false},
		{"link_sll2", "Hybrid handshake from Linux \"any\" interface (SLL2), IPv6.", framing{link: linkSLL2}, format{pcapng: true}, true},
	}
	for _, lc := range linkCases {
		cIP, sIP := ipv4C, ipv4S
		if lc.v6 {
			cIP, sIP = ipv6C, ipv6S
		}
		fl := flow{endpoint{cIP, 50003}, endpoint{sIP, 443}, lc.f}
		e := expectTLS(fl, "transport.example", hyb.states[0], true)
		add(fixture{name: lc.name, description: lc.desc, format: lc.fmtx,
			conns: []conn{{fl, tcpPackets(hyb.transcripts[0], tcpOptions{isnClient: 31337, isnServer: 7331}), e}}})
	}

	// 23. Server name with terminal control codes.
	evil := "evil\x1b[2J\x1b[31m.example"
	srv = baseServer("evil.example")
	cl = baseClient(evil)
	cevil := tlsCase(flowTLS, cl, srv, tcpOptions{isnClient: 666, isnServer: 999})
	add(fixture{name: "tls_sni_control_chars", description: "The server name carries terminal escape codes; Twinlock must print them escaped.",
		conns: []conn{cevil}})

	// 24. Encrypted Client Hello: the visible name is a cover.
	echList, echKey := echKeys("public.example")
	srv = baseServer("secret.example")
	srv.EncryptedClientHelloKeys = []tls.EncryptedClientHelloKey{echKey}
	srv.MinVersion = tls.VersionTLS13
	cl = baseClient("secret.example")
	cl.EncryptedClientHelloConfigList = echList
	cl.MinVersion = tls.VersionTLS13
	res = runTLS(tlsRun{client: cl, server: srv})
	if !res.states[0].ECHAccepted {
		log.Fatal("ECH was not accepted")
	}
	e := expectTLS(flowTLS, "public.example", res.states[0], true)
	e.ECH = true
	add(fixture{name: "tls13_ech", description: "Encrypted Client Hello: the visible name (public.example) is not the real one.",
		conns: []conn{{flowTLS, tcpPackets(res.transcripts[0], tcpOptions{isnClient: 12, isnServer: 34}), e}}})

	// 25-27. SSH.
	sshFlow := ethernetFlow(ipv4C, net.ParseIP("203.0.113.30"), 50022, 22)
	sshCase := func(name, desc string, clientKex, serverKex []string, state, reason, group string) {
		t := runSSH(clientKex, serverKex)
		ex := Expected{Client: ipv4C.String(), Server: "203.0.113.30", Port: 22, Protocol: "ssh",
			Version: strp("SSH 2.0"), Group: strp(group), State: state, Reason: reason}
		add(fixture{name: name, description: desc, conns: []conn{{sshFlow, tcpPackets(t, tcpOptions{isnClient: 2222, isnServer: 3333}), ex}}})
	}
	sshCase("ssh_pq", "SSH: both sides prefer mlkem768x25519-sha256.",
		[]string{"mlkem768x25519-sha256", "curve25519-sha256"}, []string{"mlkem768x25519-sha256", "curve25519-sha256"},
		"pq", "ok", "mlkem768x25519-sha256")
	sshCase("ssh_server_classical", "SSH: the client offers mlkem768x25519-sha256 first; the server only has curve25519-sha256.",
		[]string{"mlkem768x25519-sha256", "curve25519-sha256"}, []string{"curve25519-sha256"},
		"classical", "server", "curve25519-sha256")
	sshCase("ssh_client_classical", "SSH: the client only offers classical key exchanges.",
		[]string{"curve25519-sha256", "ecdh-sha2-nistp256"}, []string{"mlkem768x25519-sha256", "curve25519-sha256", "ecdh-sha2-nistp256"},
		"classical", "client", "curve25519-sha256")

	sshCase("ssh_client_prefers_classical", "SSH: both sides have mlkem768x25519-sha256, but the client lists curve25519-sha256 first.",
		[]string{"curve25519-sha256", "mlkem768x25519-sha256"}, []string{"mlkem768x25519-sha256", "curve25519-sha256"},
		"classical", "client", "curve25519-sha256")
	// Without the TCP handshake both SSH sides look the same: no verdict.
	t := runSSH([]string{"curve25519-sha256", "mlkem768x25519-sha256"}, []string{"mlkem768x25519-sha256", "curve25519-sha256"})
	var sshMid []packet
	for _, p := range tcpPackets(t, tcpOptions{isnClient: 2222, isnServer: 3333}) {
		if !p.isHandshk {
			sshMid = append(sshMid, p)
		}
	}
	add(fixture{name: "ssh_without_handshake", description: "SSH with the TCP handshake missing: nothing says which side is the client.",
		conns: []conn{{sshFlow, sshMid, Expected{Client: ipv4C.String(), Server: "203.0.113.30", Port: 22, Protocol: "ssh",
			State: "unknown", Reason: "partial"}}}})

	// 28-29. QUIC.
	quicFlow := ethernetFlow(ipv4C, ipv4S, 50443, 443)
	quicCase := func(name, desc, sni string, prefs []tls.CurveID) {
		cl := baseClient(sni)
		cl.NextProtos = []string{"twinlock-test"}
		cl.CurvePreferences = prefs
		srv := baseServer(sni)
		srv.NextProtos = []string{"twinlock-test"}
		t, st := runQUIC(cl, srv)
		ex := expectTLS(quicFlow, sni, st, offersPQ(cl))
		ex.Protocol, ex.Version = "quic", strp("QUIC v1")
		add(fixture{name: name, description: desc, format: format{pcapng: true}, conns: []conn{{quicFlow, udpPackets(t), ex}}})
	}
	quicCase("quic_pq", "QUIC v1 with Go defaults: X25519MLKEM768.", "quic.example", nil)
	quicCase("quic_classical", "QUIC v1; the client only offers x25519.", "quic-classic.example", []tls.CurveID{tls.X25519})

	return fx
}

// office builds examples/office.pcapng, used by `make demo`: a small office network.
func office() fixture {
	var conns []conn
	port := uint16(51000)
	next := func(server string, sport uint16) flow {
		port++
		return ethernetFlow(net.ParseIP("192.0.2.15"), net.ParseIP(server), port, sport)
	}
	isn := uint32(1)
	opt := func() tcpOptions { isn += 100000; return tcpOptions{isnClient: isn, isnServer: isn * 3} }

	conns = append(conns, tlsCase(next("198.51.100.10", 443), baseClient("intranet.example"), baseServer("intranet.example"), opt()))
	srv := baseServer("mail.example")
	srv.CurvePreferences = []tls.CurveID{tls.X25519, tls.CurveP256}
	conns = append(conns, tlsCase(next("198.51.100.11", 993), baseClient("mail.example"), srv, opt()))
	cl := baseClient("payroll.example")
	cl.MaxVersion = tls.VersionTLS12
	conns = append(conns, tlsCase(next("198.51.100.12", 443), cl, baseServer("payroll.example"), opt()))
	cl = baseClient("printer.example")
	cl.CurvePreferences = []tls.CurveID{tls.CurveP256}
	conns = append(conns, tlsCase(next("198.51.100.13", 443), cl, baseServer("printer.example"), opt()))
	fl := next("203.0.113.40", 443)
	tr := runNoAnswer(baseClient("backup.example"))
	conns = append(conns, conn{fl, dropped(tr, opt()), Expected{Client: "192.0.2.15", Server: "203.0.113.40", Port: 443,
		SNI: strp("backup.example"), Protocol: "tls", State: "unknown", Reason: "no_answer", Hint: strp("large_hello")}})
	fl = next("203.0.113.43", 443)
	cl = baseClient("partner.example")
	cl.CurvePreferences = []tls.CurveID{tls.X25519MLKEM768}
	srv = baseServer("partner.example")
	srv.CurvePreferences = []tls.CurveID{tls.X25519, tls.CurveP256}
	tr, alert := runFailing(cl, srv)
	conns = append(conns, conn{fl, tcpPackets(tr, opt()), Expected{Client: "192.0.2.15", Server: "203.0.113.43", Port: 443,
		SNI: strp("partner.example"), Protocol: "tls", State: "unknown", Reason: "failed", Alert: strp(alert), Hint: strp("pq_only")}})
	fl = next("203.0.113.41", 22)
	t := runSSH([]string{"mlkem768x25519-sha256", "curve25519-sha256"}, []string{"mlkem768x25519-sha256", "curve25519-sha256"})
	conns = append(conns, conn{fl, tcpPackets(t, opt()), Expected{Client: "192.0.2.15", Server: "203.0.113.41", Port: 22,
		Protocol: "ssh", Version: strp("SSH 2.0"), Group: strp("mlkem768x25519-sha256"), State: "pq", Reason: "ok"}})
	fl = next("203.0.113.42", 22)
	t = runSSH([]string{"mlkem768x25519-sha256", "curve25519-sha256", "ecdh-sha2-nistp256"}, []string{"ecdh-sha2-nistp256"})
	conns = append(conns, conn{fl, tcpPackets(t, opt()), Expected{Client: "192.0.2.15", Server: "203.0.113.42", Port: 22,
		Protocol: "ssh", Version: strp("SSH 2.0"), Group: strp("ecdh-sha2-nistp256"), State: "classical", Reason: "server"}})
	return fixture{name: "office", example: true, description: "A small office: intranet, mail, payroll, printer, backup, a partner's server and two SSH servers.",
		format: format{pcapng: true}, conns: conns}
}

func write(f fixture) {
	var recs []record
	var id uint16
	t := start
	for _, c := range f.conns {
		ps := c.packets
		if f.shuffleSeed != 0 {
			ps = shuffled(ps, f.shuffleSeed)
		}
		rs := render(c.flow, ps, t, &id)
		recs = append(recs, rs...)
		t = t.Add(time.Duration(len(rs)+10) * 1500 * time.Microsecond)
	}
	link := f.conns[0].flow.framing.link
	data := encodeCapture(f.format, link, recs)
	if f.truncateAt == -1 { // cut half-way through the first server packet with data
		off := captureHeaderLen(f.format)
		for i, r := range recs {
			hdr := 16
			if f.format.pcapng {
				hdr = 28
			}
			p := packetFor(f.conns[0].packets, i)
			if p != nil && !p.fromClient && len(p.payload) > 0 {
				data = data[:off+hdr+len(r.data)/2]
				break
			}
			rec := hdr + len(r.data)
			if f.format.pcapng {
				rec = 28 + (len(r.data)+3)/4*4 + 4
			}
			off += rec
		}
	} else if f.truncateAt > 0 {
		data = data[:f.truncateAt]
	}
	ext := ".pcap"
	if f.format.pcapng {
		ext = ".pcapng"
	}
	dir := *outDir
	if f.example {
		dir = *examplesDir
	}
	must(os.WriteFile(filepath.Join(dir, f.name+ext), data, 0o644))
	cf := CaseFile{Capture: f.name + ext, Description: f.description, Source: source()}
	for _, c := range f.conns {
		e := c.expected
		if e.Protocol == "tls" {
			e.HelloSize, e.HelloPackets = helloStats(c.packets)
		}
		// Copies without the server: the generator removed every acknowledgement,
		// so a ClientHello over several segments is one nobody confirmed.
		if f.serverRemoved && e.Reason == "no_answer" && e.HelloPackets != nil && *e.HelloPackets > 1 && clientGaveUp(c.packets) {
			e.Hint = strp("large_hello")
		}
		cf.Connections = append(cf.Connections, e)
	}
	j, err := json.MarshalIndent(cf, "", "  ")
	must(err)
	must(os.WriteFile(filepath.Join(dir, f.name+".json"), append(j, '\n'), 0o644))
}

// helloStats reads the ClientHello's size from the bytes Go wrote and counts
// the distinct TCP segments of the capture that carry part of it. It needs
// the client's SYN to know where the stream starts.
func helloStats(ps []packet) (*int, *int) {
	var isn uint32
	found := false
	for _, p := range ps {
		if p.fromClient && p.flags&synF != 0 {
			isn, found = p.seq, true
		}
	}
	for _, p := range ps { // without the SYN, the SYN-ACK acknowledges it
		if !found && !p.fromClient && p.flags&synF != 0 {
			isn, found = p.ack-1, true
		}
	}
	if !found {
		return nil, nil
	}
	start := isn + 1
	data := map[uint32][]byte{}
	for _, p := range ps {
		if p.fromClient && len(p.payload) > 0 {
			data[p.seq-start] = p.payload
		}
	}
	first, ok := data[0]
	if !ok || len(first) < 9 || first[0] != 22 || first[5] != 1 {
		return nil, nil
	}
	size := 4 + (int(first[6])<<16 | int(first[7])<<8 | int(first[8]))
	end := uint32(5 + size) // one record: every ClientHello here is far below 16 KB
	count := 0
	for rel := range data {
		if rel < end {
			count++
		}
	}
	return intp(size), intp(count)
}

func captureHeaderLen(f format) int {
	if !f.pcapng {
		return 24
	}
	idb := 20
	if f.nano {
		idb += 8
	}
	return 28 + idb
}

func packetFor(ps []packet, i int) *packet {
	if i < len(ps) {
		return &ps[i]
	}
	return nil
}

// shuffled swaps neighbouring data packets so that segments arrive out of
// order, keeping the TCP handshake first.
func shuffled(ps []packet, seed int64) []packet {
	out := append([]packet{}, ps...)
	idx := []int{}
	for i, p := range out {
		if len(p.payload) > 0 {
			idx = append(idx, i)
		}
	}
	sort.Ints(idx)
	for k := 0; k+1 < len(idx); k += 2 {
		if (int64(k)+seed)%3 != 0 {
			out[idx[k]], out[idx[k+1]] = out[idx[k+1]], out[idx[k]]
		}
	}
	return out
}

// clientGaveUp: the client closed, reset or sent the same segment twice.
func clientGaveUp(ps []packet) bool {
	seen := map[uint32]bool{}
	for _, p := range ps {
		if !p.fromClient {
			continue
		}
		if p.flags&(finF|rstF) != 0 {
			return true
		}
		if len(p.payload) > 0 {
			if seen[p.seq] {
				return true
			}
			seen[p.seq] = true
		}
	}
	return false
}

// noServerData: the server never answered, so a copy without its packets
// would be the same capture.
func noServerData(f fixture) bool {
	for _, c := range f.conns {
		if c.expected.Reason != "no_answer" {
			return false
		}
	}
	return true
}

func source() string {
	return "tools/fixtures: Go crypto/tls, golang.org/x/crypto/ssh and quic-go over local sockets"
}

func must(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

func main() {
	flag.Parse()
	must(os.MkdirAll(*outDir, 0o755))
	fixtures := buildFixtures()
	fixtures = append(fixtures, office())
	// Every capture that has server answers also gets a copy without them:
	// Twinlock must then report nothing as pq or classical.
	var stripped []fixture
	for _, f := range fixtures {
		if f.truncateAt != 0 || f.name == "tcp_gap_serverhello" || f.name == "tcp_midstream" || f.name == "ssh_without_handshake" || noServerData(f) {
			continue
		}
		s := f
		s.name = "noanswer_" + f.name
		s.example = false
		s.serverRemoved = true
		s.description = "Same as " + f.name + ", with every packet the server sent removed."
		s.conns = nil
		for _, c := range f.conns {
			var ps []packet
			if c.packets[0].tcp {
				ps = withoutServerData(c.packets)
			} else {
				for _, p := range c.packets {
					if p.fromClient {
						ps = append(ps, p)
					}
				}
			}
			s.conns = append(s.conns, conn{c.flow, ps, noAnswer(c.expected)})
		}
		s.shuffleSeed = 0
		stripped = append(stripped, s)
	}
	for _, f := range append(fixtures, stripped...) {
		write(f)
	}
	fmt.Printf("wrote %d captures to %s\n", len(fixtures)+len(stripped), *outDir)
	_ = errors.New
}
