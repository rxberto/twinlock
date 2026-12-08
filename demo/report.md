# Inventario criptográfico

Generado el 2026-11-08 00:00 UTC por Twinlock 1.0.0.

> **No es una certificación.** Este informe no certifica el cumplimiento de ninguna norma ni guía (ni el ENS, ni la hoja de ruta del CCN, ni la guía CCN-TEC 009). Describe lo que Twinlock vio en las fuentes indicadas, en el momento en que se tomaron. Lo que no vio no aparece, y lo que no puede saber queda «por completar».

## Resumen

| Dato | Valor | Origen |
|---|---|---|
| Servicios | 23 | medido |
| Conexiones vistas | 504 | medido |
| Por cambiar | 16 | medido |
| Ya postcuánticos | 7 | medido |
| Sin datos suficientes | 1 | medido |

## Las cinco más urgentes

1. **atm-switch.example (198.51.100.20:443)** (Clásico): El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).
2. **hr.example (198.51.100.15:443)** (Clásico): El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).
3. **payroll.example (198.51.100.12:443)** (Clásico): El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).
4. **printer.example (198.51.100.13:443)** (Clásico): Los clientes no piden intercambio postcuántico. Hay que actualizar los programas o equipos que se conectan.
5. **branch1.example (192.0.2.1:443)** (Clásico): El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

Orden de urgencia (regla asumida): primero el intercambio de claves clásico, porque lo que se graba hoy podrá descifrarse mañana; luego lo que falla, luego lo desconocido y al final lo postcuántico. Dentro de cada grupo, lo más usado primero.

## Inventario

### atm-switch.example (198.51.100.20:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 198.51.100.20, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 203.0.113.10
  - 203.0.113.11
  - 203.0.113.12
  - 203.0.113.13
  - 203.0.113.14
  - 203.0.113.15
  - 203.0.113.16
  - 203.0.113.17
  - 203.0.113.18
  - 203.0.113.19
  - 203.0.113.20
  - 203.0.113.21
  - 203.0.113.22
  - 203.0.113.23
  - 203.0.113.24
  - 203.0.113.25
  - 203.0.113.26
  - 203.0.113.27
  - 203.0.113.28
  - 203.0.113.29
  - y 37 más
- **Conexiones vistas:** 57 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### hr.example (198.51.100.15:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 198.51.100.15, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.101
  - 198.51.100.106
  - 198.51.100.108
  - 198.51.100.111
  - 198.51.100.114
  - 198.51.100.123
  - 198.51.100.124
  - 198.51.100.125
  - 198.51.100.130
  - 198.51.100.131
  - 198.51.100.133
  - 198.51.100.135
  - 198.51.100.136
  - 198.51.100.139
  - 198.51.100.140
  - 198.51.100.142
  - 198.51.100.144
  - 198.51.100.145
  - 198.51.100.147
  - 198.51.100.149
  - y 13 más
- **Conexiones vistas:** 33 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### payroll.example (198.51.100.12:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 198.51.100.12, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.101
  - 198.51.100.102
  - 198.51.100.103
  - 198.51.100.105
  - 198.51.100.107
  - 198.51.100.108
  - 198.51.100.109
  - 198.51.100.110
  - 198.51.100.112
  - 198.51.100.113
  - 198.51.100.115
  - 198.51.100.118
  - 198.51.100.119
  - 198.51.100.120
  - 198.51.100.121
  - 198.51.100.128
  - 198.51.100.132
  - 198.51.100.133
  - 198.51.100.136
  - 198.51.100.137
  - y 11 más
- **Conexiones vistas:** 31 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### printer.example (198.51.100.13:443): Clásico

Los clientes no piden intercambio postcuántico. Hay que actualizar los programas o equipos que se conectan.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 198.51.100.13, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** secp256r1 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.100
  - 198.51.100.104
  - 198.51.100.107
  - 198.51.100.110
  - 198.51.100.112
  - 198.51.100.113
  - 198.51.100.115
  - 198.51.100.117
  - 198.51.100.118
  - 198.51.100.122
  - 198.51.100.127
  - 198.51.100.128
  - 198.51.100.134
  - 198.51.100.135
  - 198.51.100.148
  - 198.51.100.150
  - 198.51.100.151
  - 198.51.100.154
  - 198.51.100.156
  - 198.51.100.159
  - y 6 más
- **Conexiones vistas:** 26 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### branch1.example (192.0.2.1:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 192.0.2.1, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 192.0.2.10
  - 192.0.2.11
  - 192.0.2.12
  - 192.0.2.13
  - 192.0.2.14
  - 192.0.2.15
  - 192.0.2.16
  - 192.0.2.17
  - 192.0.2.18
  - 192.0.2.19
  - 192.0.2.20
- **Conexiones vistas:** 11 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### branch3.example (192.0.2.129:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 192.0.2.129, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 192.0.2.138
  - 192.0.2.139
  - 192.0.2.140
  - 192.0.2.141
  - 192.0.2.142
  - 192.0.2.143
  - 192.0.2.144
  - 192.0.2.145
  - 192.0.2.146
  - 192.0.2.147
  - 192.0.2.148
- **Conexiones vistas:** 11 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### branch4.example (192.0.2.193:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 192.0.2.193, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 192.0.2.202
  - 192.0.2.203
  - 192.0.2.204
  - 192.0.2.205
  - 192.0.2.206
  - 192.0.2.207
  - 192.0.2.208
  - 192.0.2.209
  - 192.0.2.210
  - 192.0.2.211
  - 192.0.2.212
- **Conexiones vistas:** 11 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### branch2.example (192.0.2.65:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 192.0.2.65, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 192.0.2.74
  - 192.0.2.75
  - 192.0.2.76
  - 192.0.2.77
  - 192.0.2.78
  - 192.0.2.79
  - 192.0.2.80
  - 192.0.2.81
  - 192.0.2.82
  - 192.0.2.83
  - 192.0.2.84
- **Conexiones vistas:** 11 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### card-network.example (203.0.113.201:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.201, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.11
  - 198.51.100.12
- **Conexiones vistas:** 2 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### market-data.example (203.0.113.203:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.203, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.11
  - 198.51.100.20
- **Conexiones vistas:** 2 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### auditor.example (203.0.113.209:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.209, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.11
  - 198.51.100.12
- **Conexiones vistas:** 2 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### tax-office.example (203.0.113.200:443): Clásico

Usa TLS 1.2 o anterior, que no admite intercambio postcuántico. Hay que pasar a TLS 1.3.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.200, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.2 (medido)
- **Dependencias (quién se conecta):** 198.51.100.11 (medido)
- **Conexiones vistas:** 1 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### id-check.example (203.0.113.206:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.206, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta):** 198.51.100.11 (medido)
- **Conexiones vistas:** 1 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### insurer.example (203.0.113.208:443): Clásico

Usa TLS 1.2 o anterior, que no admite intercambio postcuántico. Hay que pasar a TLS 1.3.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.208, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.2 (medido)
- **Dependencias (quién se conecta):** 198.51.100.12 (medido)
- **Conexiones vistas:** 1 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### branch5.example (198.51.100.30:443): Clásico

El servidor rechaza el intercambio postcuántico que le ofrecen los clientes. Hay que actualizarlo o activar un método postcuántico (por ejemplo X25519MLKEM768).

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 198.51.100.30, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Clásico (medido)
- **Algoritmos y fortaleza:** x25519 (medido): clásico, no resiste un ordenador cuántico (asumido)
- **Certificado:** la sonda no pudo leer la cadena de certificados (medido)
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta):** no se vio ningún cliente (medido)
- **Conexiones vistas:** 0 (medido)
- **Fuentes:** probe-2026-11.json (medido)

### sms-gateway.example (203.0.113.204:443): Desconocido

La conexión no llega a establecerse. Hay que averiguar por qué antes de migrar.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.204, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Desconocido (medido)
- **Algoritmos y fortaleza:** no se vio ninguno
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta):** 198.51.100.11 (medido)
- **Conexiones vistas:** 1 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### intranet.example (198.51.100.10:443): Postcuántico

Ya usa intercambio de claves postcuántico.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 198.51.100.10, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Postcuántico (medido)
- **Algoritmos y fortaleza:** X25519MLKEM768 (medido): postcuántico, nivel NIST 3 (asumido, FIPS 203-205)
- **Certificado** (medido):
  - CN=intranet.example: firma ecdsa-with-SHA256, clave ecdsa de 256 bits, caduca 2027-06-30T00:00:00+00:00 (firma clásica (lo normal hoy; se cambiará cuando haya autoridades de certificación postcuánticas))
  - solo se leyó el certificado final, no los intermedios (Python anterior a 3.13)
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 192.0.2.10
  - 192.0.2.11
  - 192.0.2.12
  - 192.0.2.13
  - 192.0.2.138
  - 192.0.2.139
  - 192.0.2.14
  - 192.0.2.140
  - 192.0.2.141
  - 192.0.2.142
  - 192.0.2.143
  - 192.0.2.144
  - 192.0.2.145
  - 192.0.2.146
  - 192.0.2.147
  - 192.0.2.148
  - 192.0.2.15
  - 192.0.2.16
  - 192.0.2.17
  - 192.0.2.18
  - y 98 más
- **Conexiones vistas:** 118 (medido)
- **Fuentes:** bank-2026-11.pcapng, probe-2026-11.json (medido)

### mail.example (198.51.100.11:993): Postcuántico

Ya usa intercambio de claves postcuántico.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 198.51.100.11, puerto 993 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Postcuántico (medido)
- **Algoritmos y fortaleza:** X25519MLKEM768 (medido): postcuántico, nivel NIST 3 (asumido, FIPS 203-205)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 192.0.2.10
  - 192.0.2.11
  - 192.0.2.12
  - 192.0.2.13
  - 192.0.2.138
  - 192.0.2.139
  - 192.0.2.14
  - 192.0.2.140
  - 192.0.2.141
  - 192.0.2.142
  - 192.0.2.143
  - 192.0.2.144
  - 192.0.2.145
  - 192.0.2.146
  - 192.0.2.147
  - 192.0.2.148
  - 192.0.2.15
  - 192.0.2.16
  - 192.0.2.17
  - 192.0.2.18
  - y 98 más
- **Conexiones vistas:** 118 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### vpn.example (198.51.100.16:443): Postcuántico

Ya usa intercambio de claves postcuántico.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 198.51.100.16, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Postcuántico (medido)
- **Algoritmos y fortaleza:** X25519MLKEM768 (medido): postcuántico, nivel NIST 3 (asumido, FIPS 203-205)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.102
  - 198.51.100.104
  - 198.51.100.105
  - 198.51.100.106
  - 198.51.100.109
  - 198.51.100.111
  - 198.51.100.116
  - 198.51.100.117
  - 198.51.100.120
  - 198.51.100.121
  - 198.51.100.122
  - 198.51.100.123
  - 198.51.100.125
  - 198.51.100.126
  - 198.51.100.127
  - 198.51.100.129
  - 198.51.100.130
  - 198.51.100.138
  - 198.51.100.139
  - 198.51.100.140
  - y 13 más
- **Conexiones vistas:** 33 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### files.example (198.51.100.14:22): Postcuántico

Ya usa intercambio de claves postcuántico.

- **Tipo de activo:** servicio de red (SSH, TCP) (medido)
- **Localización en la red:** 198.51.100.14, puerto 22 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Postcuántico (medido)
- **Algoritmos y fortaleza:** mlkem768x25519-sha256 (medido): postcuántico, nivel NIST 3 (asumido, FIPS 203-205)
- **Certificado:** *por completar: SSH no usa certificados X.509*
- **Versiones de protocolo:** SSH 2.0 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 192.0.2.1
  - 192.0.2.129
  - 192.0.2.193
  - 192.0.2.65
  - 198.51.100.100
  - 198.51.100.103
  - 198.51.100.114
  - 198.51.100.116
  - 198.51.100.119
  - 198.51.100.124
  - 198.51.100.126
  - 198.51.100.129
  - 198.51.100.131
  - 198.51.100.132
  - 198.51.100.134
  - 198.51.100.137
  - 198.51.100.138
  - 198.51.100.142
  - 198.51.100.144
  - 198.51.100.145
  - y 9 más
- **Conexiones vistas:** 29 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### mail-relay.example (203.0.113.205:443): Postcuántico

Ya usa intercambio de claves postcuántico.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.205, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Postcuántico (medido)
- **Algoritmos y fortaleza:** X25519MLKEM768 (medido): postcuántico, nivel NIST 3 (asumido, FIPS 203-205)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.15
  - 198.51.100.20
- **Conexiones vistas:** 2 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### payments.example (203.0.113.207:443): Postcuántico

Ya usa intercambio de claves postcuántico.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.207, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Postcuántico (medido)
- **Algoritmos y fortaleza:** X25519MLKEM768 (medido): postcuántico, nivel NIST 3 (asumido, FIPS 203-205)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta)** (medido):
  - 198.51.100.11
  - 198.51.100.20
- **Conexiones vistas:** 2 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

### cloud-backup.example (203.0.113.202:443): Postcuántico

Ya usa intercambio de claves postcuántico.

- **Tipo de activo:** servicio de red (TLS, TCP) (medido)
- **Localización en la red:** 203.0.113.202, puerto 443 (medido)
- **Ubicación física:** *por completar*
- **Valor de los datos:** *por completar*
- **Clasificación:** *por completar*
- **Intercambio de claves:** Postcuántico (medido)
- **Algoritmos y fortaleza:** X25519MLKEM768 (medido): postcuántico, nivel NIST 3 (asumido, FIPS 203-205)
- **Certificado:** *por completar: no se sondeó (twinlock probe lo lee)*
- **Versiones de protocolo:** TLS 1.3 (medido)
- **Dependencias (quién se conecta):** 198.51.100.12 (medido)
- **Conexiones vistas:** 1 (medido)
- **Fuentes:** bank-2026-11.pcapng (medido)

## Mapa de dependencias

Quién se conecta a qué (medido).

| Cliente | Servicios |
|---|---|
| 192.0.2.1 | files.example (198.51.100.14:22) |
| 192.0.2.10 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.11 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.12 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.129 | files.example (198.51.100.14:22) |
| 192.0.2.13 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.138 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.139 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.14 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.140 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.141 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.142 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.143 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.144 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.145 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.146 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.147 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.148 | branch3.example (192.0.2.129:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.15 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.16 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.17 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.18 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.19 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.193 | files.example (198.51.100.14:22) |
| 192.0.2.20 | branch1.example (192.0.2.1:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.202 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.203 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.204 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.205 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.206 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.207 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.208 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.209 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.210 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.211 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.212 | branch4.example (192.0.2.193:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.65 | files.example (198.51.100.14:22) |
| 192.0.2.74 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.75 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.76 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.77 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.78 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.79 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.80 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.81 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.82 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.83 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 192.0.2.84 | branch2.example (192.0.2.65:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.100 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443) |
| 198.51.100.101 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.102 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.103 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.104 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.105 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.106 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.107 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.108 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.109 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.11 | auditor.example (203.0.113.209:443)<br>card-network.example (203.0.113.201:443)<br>id-check.example (203.0.113.206:443)<br>market-data.example (203.0.113.203:443)<br>payments.example (203.0.113.207:443)<br>sms-gateway.example (203.0.113.204:443)<br>tax-office.example (203.0.113.200:443) |
| 198.51.100.110 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.111 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.112 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.113 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.114 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.115 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.116 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.117 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.118 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.119 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.12 | auditor.example (203.0.113.209:443)<br>card-network.example (203.0.113.201:443)<br>cloud-backup.example (203.0.113.202:443)<br>insurer.example (203.0.113.208:443) |
| 198.51.100.120 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.121 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.122 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.123 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.124 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.125 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.126 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.127 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.128 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.129 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.130 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.131 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.132 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.133 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.134 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443) |
| 198.51.100.135 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443) |
| 198.51.100.136 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.137 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.138 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.139 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.140 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.141 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.142 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.143 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.144 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.145 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.146 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.147 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.148 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.149 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.15 | mail-relay.example (203.0.113.205:443) |
| 198.51.100.150 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443) |
| 198.51.100.151 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.152 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.153 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.154 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443) |
| 198.51.100.155 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.156 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443) |
| 198.51.100.157 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.158 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.159 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443) |
| 198.51.100.160 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.161 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.162 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.163 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.164 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>printer.example (198.51.100.13:443)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.165 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.166 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.167 | files.example (198.51.100.14:22)<br>hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993) |
| 198.51.100.168 | files.example (198.51.100.14:22)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.169 | intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443)<br>printer.example (198.51.100.13:443) |
| 198.51.100.170 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.171 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.172 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>payroll.example (198.51.100.12:443) |
| 198.51.100.173 | hr.example (198.51.100.15:443)<br>intranet.example (198.51.100.10:443)<br>mail.example (198.51.100.11:993)<br>vpn.example (198.51.100.16:443) |
| 198.51.100.20 | mail-relay.example (203.0.113.205:443)<br>market-data.example (203.0.113.203:443)<br>payments.example (203.0.113.207:443) |
| 203.0.113.10 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.11 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.12 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.13 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.14 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.15 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.16 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.17 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.18 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.19 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.20 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.21 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.22 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.23 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.24 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.25 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.26 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.27 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.28 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.29 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.30 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.31 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.32 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.33 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.34 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.35 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.36 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.37 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.38 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.39 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.40 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.41 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.42 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.43 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.44 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.45 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.46 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.47 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.48 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.49 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.70 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.71 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.72 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.73 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.74 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.75 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.76 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.77 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.78 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.79 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.80 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.81 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.82 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.83 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.84 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.85 | atm-switch.example (198.51.100.20:443) |
| 203.0.113.86 | atm-switch.example (198.51.100.20:443) |

## Fuentes

- bank-2026-11.pcapng
- probe-2026-11.json
