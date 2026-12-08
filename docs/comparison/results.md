# Results

Written by `make compare` (scripts/compare.py). Do not edit by hand.

74 captures: 40 complete conversations (45 connections) and 34 with the server's packets or the start cut out (46 connections).

| Tool | Right, complete | Right, cut | Said post-quantum when it was not | Gave a verdict where none can be given | Said unknown when it could know |
|---|---|---|---|---|---|
| Twinlock 0.8.0 | 45 of 45 | 46 of 46 | 0 | 0 | 0 |
| Zeek 9.0.2 | 41 of 45 | 46 of 46 | 0 | 0 | 4 |
| tshark 4.4.19 | 37 of 45 | 46 of 46 | 1 | 1 | 6 |

Per capture (expected states, then each tool's):

| Capture | Expected | Twinlock 0.8.0 | Zeek 9.0.2 | tshark 4.4.19 |
|---|---|---|---|---|
| `capture_truncated` | unknown | unknown | unknown | unknown |
| `link_ipv6` | pq | pq | pq | pq |
| `link_loop` | pq | pq | unknown ✗ | pq |
| `link_null_macos` | pq | pq | pq | pq |
| `link_qinq` | pq | pq | pq | pq |
| `link_raw_ip` | pq | pq | pq | pq |
| `link_sll` | pq | pq | pq | pq |
| `link_sll2` | pq | pq | pq | pq |
| `link_vlan` | pq | pq | pq | pq |
| `noanswer_link_ipv6` | unknown | unknown | unknown | unknown |
| `noanswer_link_loop` | unknown | unknown | unknown | unknown |
| `noanswer_link_null_macos` | unknown | unknown | unknown | unknown |
| `noanswer_link_qinq` | unknown | unknown | unknown | unknown |
| `noanswer_link_raw_ip` | unknown | unknown | unknown | unknown |
| `noanswer_link_sll` | unknown | unknown | unknown | unknown |
| `noanswer_link_sll2` | unknown | unknown | unknown | unknown |
| `noanswer_link_vlan` | unknown | unknown | unknown | unknown |
| `noanswer_office` | unknown, unknown, unknown, unknown, unknown, unknown, unknown, unknown | unknown, unknown, unknown, unknown, unknown, unknown, unknown, unknown | unknown, unknown, unknown, unknown, unknown, unknown, unknown, unknown | unknown, unknown, unknown, unknown, unknown, unknown, unknown, unknown |
| `noanswer_quic_classical` | unknown | unknown | unknown | unknown |
| `noanswer_quic_pq` | unknown | unknown | unknown | unknown |
| `noanswer_ssh_client_classical` | unknown | unknown | unknown | unknown |
| `noanswer_ssh_client_prefers_classical` | unknown | unknown | unknown | unknown |
| `noanswer_ssh_pq` | unknown | unknown | unknown | unknown |
| `noanswer_ssh_server_classical` | unknown | unknown | unknown | unknown |
| `noanswer_tcp_duplicates` | unknown | unknown | unknown | unknown |
| `noanswer_tcp_out_of_order` | unknown | unknown | unknown | unknown |
| `noanswer_tcp_port_reuse` | unknown, unknown | unknown, unknown | unknown, unknown | unknown, unknown |
| `noanswer_tcp_reuse_without_syn` | unknown, unknown | unknown, unknown | unknown, unknown | unknown, unknown |
| `noanswer_tcp_seq_wraparound` | unknown | unknown | unknown | unknown |
| `noanswer_tcp_synack_other_syn` | unknown, unknown | unknown, unknown | unknown, unknown | unknown, unknown |
| `noanswer_tls12_ecdhe` | unknown | unknown | unknown | unknown |
| `noanswer_tls12_resumed` | unknown, unknown | unknown, unknown | unknown, unknown | unknown, unknown |
| `noanswer_tls12_rsa` | unknown | unknown | unknown | unknown |
| `noanswer_tls13_client_classical` | unknown | unknown | unknown | unknown |
| `noanswer_tls13_ech` | unknown | unknown | unknown | unknown |
| `noanswer_tls13_hrr_classical` | unknown | unknown | unknown | unknown |
| `noanswer_tls13_hrr_pq` | unknown | unknown | unknown | unknown |
| `noanswer_tls13_hybrid` | unknown | unknown | unknown | unknown |
| `noanswer_tls13_resumed` | unknown, unknown | unknown, unknown | unknown, unknown | unknown, unknown |
| `noanswer_tls13_server_refuses` | unknown | unknown | unknown | unknown |
| `noanswer_tls_failed_no_common_group` | unknown | unknown | unknown | unknown |
| `noanswer_tls_failed_version` | unknown | unknown | unknown | unknown |
| `noanswer_tls_sni_control_chars` | unknown | unknown | unknown | unknown |
| `quic_classical` | classical | classical | classical | classical |
| `quic_pq` | pq | pq | pq | pq |
| `ssh_client_classical` | classical | classical | classical | unknown ✗ |
| `ssh_client_prefers_classical` | classical | classical | classical | unknown ✗ |
| `ssh_pq` | pq | pq | pq | unknown ✗ |
| `ssh_server_classical` | classical | classical | classical | unknown ✗ |
| `ssh_without_handshake` | unknown | unknown | unknown | unknown |
| `tcp_duplicates` | pq | pq | pq | pq |
| `tcp_gap_serverhello` | unknown | unknown | unknown | unknown |
| `tcp_midstream` | pq | pq | unknown ✗ | pq |
| `tcp_out_of_order` | pq | pq | pq | pq |
| `tcp_port_reuse` | classical, pq | classical, pq | classical, pq | classical, pq |
| `tcp_reuse_without_syn` | unknown, pq | unknown, pq | unknown, unknown ✗ | pq, unknown ✗ |
| `tcp_seq_wraparound` | pq | pq | pq | pq |
| `tcp_synack_other_syn` | unknown, classical | unknown, classical | unknown, unknown ✗ | classical, unknown ✗ |
| `tls12_ecdhe` | classical | classical | classical | classical |
| `tls12_resumed` | classical, classical | classical, classical | classical, classical | classical, classical |
| `tls12_rsa` | classical | classical | classical | classical |
| `tls13_client_classical` | classical | classical | classical | classical |
| `tls13_ech` | pq | pq | pq | pq |
| `tls13_hrr_classical` | classical | classical | classical | classical |
| `tls13_hrr_pq` | pq | pq | pq | pq |
| `tls13_hybrid` | pq | pq | pq | pq |
| `tls13_resumed` | pq, pq | pq, pq | pq, pq | pq, pq |
| `tls13_server_refuses` | classical | classical | classical | classical |
| `tls_failed_no_common_group` | unknown | unknown | unknown | unknown |
| `tls_failed_version` | unknown | unknown | unknown | unknown |
| `tls_large_hello_dropped` | unknown | unknown | unknown | unknown |
| `tls_no_answer` | unknown | unknown | unknown | unknown |
| `tls_small_hello_dropped` | unknown | unknown | unknown | unknown |
| `tls_sni_control_chars` | pq | pq | pq | pq |
