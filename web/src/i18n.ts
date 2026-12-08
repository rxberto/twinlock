// Every word the interface shows, in Spanish and English, chosen by the browser.
// Plain words first; the technical terms only appear in "Technical detail".

export type Lang = "es" | "en";

export function browserLang(languages: readonly string[] = navigator.languages): Lang {
  for (const l of languages) {
    if (l.toLowerCase().startsWith("es")) return "es";
    if (l.toLowerCase().startsWith("en")) return "en";
  }
  return "en";
}

const es = {
  appName: "Twinlock",
  demoBadge: "Demo con un banco de ejemplo",
  headline: (total: number, need: number) =>
    need === 0
      ? total === 1
        ? "La única conexión ya usa candado nuevo"
        : `Las ${total} conexiones ya usan candado nuevo`
      : `De ${total} ${total === 1 ? "conexión" : "conexiones"}, ${need} ${need === 1 ? "necesita" : "necesitan"} candado nuevo`,
  headlineEmpty: "Todavía no hay conexiones",
  probedOnly: (n: number) =>
    n === 1 ? "Cuenta también 1 servicio visto solo por la sonda." : `Cuenta también ${n} servicios vistos solo por la sonda.`,
  originNote: (o: string) => `Cifras ${o} en tus capturas y sondas; la prioridad es un supuesto que puedes cambiar.`,
  originNoteDemo: (o: string) => `Cifras ${o} en los datos de ejemplo; la prioridad es un supuesto que puedes cambiar.`,
  origin: { measured: "medidas", modelled: "calculadas con un modelo", assumed: "supuestas" },
  colScoreOrigin: "Prioridad (supuesto)",
  subline: (services: number, at: string) => `${services} servicios · visto hasta el ${at}`,
  navMap: "Mapa",
  navConnections: "Conexiones",
  navOpen: "Abrir captura",
  navReport: "Informe",
  navWhatIf: "¿Y si lo cambio?",
  navSatellite: "Satélites",
  navChat: "Preguntar",
  skip: "Saltar al contenido",
  states: { pq: "Candado nuevo", classical: "Candado antiguo", unknown: "No se sabe" },
  stateHelp: {
    pq: "Ya resiste a los ordenadores cuánticos.",
    classical: "Lo que viaja hoy podría leerse mañana.",
    unknown: "No se pudo ver qué candado usa.",
  },
  filter: "Mostrar",
  all: "Todos",
  search: "Buscar servicio o grupo",
  zoomIn: "Acercar",
  zoomOut: "Alejar",
  zoomReset: "Encajar",
  mapTitle: "Quién se conecta a qué, y con qué candado",
  mapHelp:
    "A la izquierda, quién se conecta, agrupado por el tipo de enlace. A la derecha, cada servicio con su candado. Cuanto más gruesa la banda, más conexiones.",
  whoConnects: "Quién se conecta",
  toWhat: "A qué servicio",
  machines: (n: number) => (n === 1 ? "1 máquina" : `${n} máquinas`),
  connections: (n: number) => (n === 1 ? "1 conexión" : `${n} conexiones`),
  noMatch: "Nada coincide con la búsqueda.",
  groupLabel: (profile: string, kind: string | null) =>
    `${kindName.es[kind ?? ""] ?? kindName.es[""]} · ${profileName.es[profile] ?? profile}`,
  tableCaption: "Servicios, del más urgente al que ya está bien",
  colService: "Servicio",
  colState: "Candado",
  colClients: "Conexiones",
  colWhy: "Por qué",
  colScore: "Prioridad",
  sortBy: (c: string) => `Ordenar por ${c}`,
  open: "Ver ficha",
  back: "Volver",
  sheetWhat: "Qué pasa",
  sheetWho: "Quién lo frena",
  sheetDo: "Qué hacer",
  sheetUsers: "Quién lo usa",
  sheetTech: "Detalle técnico",
  priority: "Prioridad",
  priorityHelp: "Cuanto más alta, antes conviene cambiarlo. Cada número de la cuenta es un supuesto que se puede cambiar.",
  versions: "Versiones",
  groups: "Intercambio de claves",
  reasons: "Motivos (códigos)",
  certificate: "Firma del certificado",
  notProbed: "no se ha sondeado",
  profiles: "Enlaces de sus clientes",
  id: "Identificador",
  dropTitle: "Mira una captura tuya",
  dropHelp:
    "Arrastra aquí un archivo .pcap o .pcapng, o elígelo. Se lee en este ordenador y no se guarda.",
  dropChoose: "Elegir archivo",
  dropReading: "Leyendo…",
  dropDemo:
    "La demo no lee capturas: para mirar las tuyas, instala Twinlock y abre `twinlock ui`. Así nada sale de tu ordenador.",
  dropError: "No se ha podido leer",
  dropBad: "No es una captura que Twinlock sepa leer: tiene que ser un archivo .pcap o .pcapng completo.",
  dropTooBig: "El archivo pasa de 100 MB. Recórtalo o léelo con `twinlock scan`.",
  dropDetail: "Detalle",
  dropTruncated:
    "La captura está cortada: el archivo termina a mitad de un paquete. Lo que sale abajo puede estar incompleto; no lo des por bueno.",
  dropResult: (n: number) => (n === 1 ? "1 conexión encontrada" : `${n} conexiones encontradas`),
  dropNone: "No hay saludos TLS, SSH ni QUIC en esta captura.",
  colClient: "Cliente",
  colServer: "Servidor",
  reportTitle: "Informe para enseñar",
  reportHelp: "El informe en español, listo para imprimir o enviar. No es una certificación.",
  reportDownloadHtml: "Descargar (HTML)",
  reportDownloadMd: "Descargar (Markdown)",
  reportFrame: "Vista previa del informe",
  emptyTwin:
    "Este gemelo está vacío. Importa capturas con `twinlock twin import` o abre una captura aquí.",
  loadError: "No se ha podido cargar el gemelo",
  retry: "Reintentar",
  changesTitle: "Qué ha cambiado este mes",
  changesNone: "Nada ha cambiado en el último mes.",
  changesMore: (n: number) => `y ${n} cambios más en el informe`,
  changeKind: {
    machine_appeared: "Máquina nueva",
    machine_gone: "Máquina que ya no se ve",
    service_appeared: "Servicio nuevo",
    service_gone: "Servicio que ya no se ve",
    state_changed: "Cambia el candado",
    version_changed: "Cambia la versión",
    group_changed: "Cambia el intercambio de claves",
    certificate_changed: "Cambia el certificado",
    link_appeared: "Conexión nueva",
    link_gone: "Conexión que ya no se ve",
  },
  loading: "Cargando…",
  language: "Idioma",
  footer: "Todo se queda en este ordenador. Sin telemetría.",
  footerDemo: "Datos de ejemplo: nombres .example y direcciones de documentación.",
} as const;

type Lockable = "pq" | "classical" | "unknown";
type Mapped = { [K in keyof typeof es]: (typeof es)[K] extends (...a: infer A) => string ? (...a: A) => string : (typeof es)[K] extends string ? string : (typeof es)[K] extends Record<string, string> ? Record<string, string> : never };
type Texts = Omit<Mapped, "states" | "stateHelp"> & {
  states: Record<Lockable, string>;
  stateHelp: Record<Lockable, string>;
};

const en: Texts = {
  appName: "Twinlock",
  demoBadge: "Demo with an example bank",
  headline: (total, need) =>
    need === 0
      ? total === 1
        ? "The only connection already uses the new lock"
        : `All ${total} connections already use the new lock`
      : `Of ${total} ${total === 1 ? "connection" : "connections"}, ${need} ${need === 1 ? "needs" : "need"} a new lock`,
  headlineEmpty: "No connections yet",
  probedOnly: (n) =>
    n === 1 ? "It also counts 1 service seen only by the probe." : `It also counts ${n} services seen only by the probe.`,
  originNote: (o) => `Figures ${o} in your captures and probes; the priority is an assumption you can change.`,
  originNoteDemo: (o) => `Figures ${o} in the example data; the priority is an assumption you can change.`,
  origin: { measured: "measured", modelled: "worked out by a model", assumed: "assumed" },
  colScoreOrigin: "Priority (assumed)",
  subline: (services, at) => `${services} services · seen until ${at}`,
  navMap: "Map",
  navConnections: "Connections",
  navOpen: "Open a capture",
  navReport: "Report",
  navWhatIf: "What if I change it?",
  navSatellite: "Satellites",
  navChat: "Ask",
  skip: "Skip to content",
  states: { pq: "New lock", classical: "Old lock", unknown: "Not known" },
  stateHelp: {
    pq: "It already resists quantum computers.",
    classical: "What travels today could be read tomorrow.",
    unknown: "Which lock it uses could not be seen.",
  },
  filter: "Show",
  all: "All",
  search: "Search a service or group",
  zoomIn: "Zoom in",
  zoomOut: "Zoom out",
  zoomReset: "Fit",
  mapTitle: "Who connects to what, and with which lock",
  mapHelp:
    "On the left, who connects, grouped by the kind of link. On the right, each service with its lock. The wider the band, the more connections.",
  whoConnects: "Who connects",
  toWhat: "To which service",
  machines: (n) => (n === 1 ? "1 machine" : `${n} machines`),
  connections: (n) => (n === 1 ? "1 connection" : `${n} connections`),
  noMatch: "Nothing matches the search.",
  groupLabel: (profile, kind) =>
    `${kindName.en[kind ?? ""] ?? kindName.en[""]} · ${profileName.en[profile] ?? profile}`,
  tableCaption: "Services, from the most urgent to the ones already fine",
  colService: "Service",
  colState: "Lock",
  colClients: "Connections",
  colWhy: "Why",
  colScore: "Priority",
  sortBy: (c) => `Sort by ${c}`,
  open: "Open",
  back: "Back",
  sheetWhat: "What is going on",
  sheetWho: "Who holds it back",
  sheetDo: "What to do",
  sheetUsers: "Who uses it",
  sheetTech: "Technical detail",
  priority: "Priority",
  priorityHelp: "The higher, the sooner it should change. Every number in the sum is an assumption you can change.",
  versions: "Versions",
  groups: "Key exchange",
  reasons: "Reasons (codes)",
  certificate: "Certificate signature",
  notProbed: "not probed",
  profiles: "Its clients' links",
  id: "Identifier",
  dropTitle: "Look at a capture of your own",
  dropHelp:
    "Drop a .pcap or .pcapng file here, or choose it. It is read on this computer and not kept.",
  dropChoose: "Choose a file",
  dropReading: "Reading…",
  dropDemo:
    "The demo does not read captures: to look at yours, install Twinlock and run `twinlock ui`. That way nothing leaves your computer.",
  dropError: "Could not read it",
  dropBad: "This is not a capture Twinlock can read: it has to be a complete .pcap or .pcapng file.",
  dropTooBig: "The file is larger than 100 MB. Cut it or read it with `twinlock scan`.",
  dropDetail: "Detail",
  dropTruncated:
    "The capture is cut short: the file ends in the middle of a packet. What is shown below may be incomplete; do not take it as the whole story.",
  dropResult: (n) => (n === 1 ? "1 connection found" : `${n} connections found`),
  dropNone: "There are no TLS, SSH or QUIC handshakes in this capture.",
  colClient: "Client",
  colServer: "Server",
  reportTitle: "A report to show",
  reportHelp: "The report in Spanish, ready to print or send. It is not a certification.",
  reportDownloadHtml: "Download (HTML)",
  reportDownloadMd: "Download (Markdown)",
  reportFrame: "Preview of the report",
  emptyTwin:
    "This twin is empty. Import captures with `twinlock twin import` or open a capture here.",
  loadError: "Could not load the twin",
  retry: "Try again",
  changesTitle: "What changed this month",
  changesNone: "Nothing changed in the last month.",
  changesMore: (n) => `and ${n} more changes in the report`,
  changeKind: {
    machine_appeared: "New machine",
    machine_gone: "Machine no longer seen",
    service_appeared: "New service",
    service_gone: "Service no longer seen",
    state_changed: "Lock changed",
    version_changed: "Version changed",
    group_changed: "Key exchange changed",
    certificate_changed: "Certificate changed",
    link_appeared: "New connection",
    link_gone: "Connection no longer seen",
  },
  loading: "Loading…",
  language: "Language",
  footer: "Everything stays on this computer. No telemetry.",
  footerDemo: "Example data: .example names and documentation addresses.",
};

const profileName: Record<Lang, Record<string, string>> = {
  es: { lan: "red local", fibre: "fibra", internet: "internet", "4g": "4G", "5g": "5G",
        satellite: "satélite", unknown: "enlace sin declarar", wifi: "wifi", adsl: "ADSL",
        leo: "satélite de órbita baja", geo: "satélite geoestacionario",
        iot_satellite: "satélite para máquinas" },
  en: { lan: "local network", fibre: "fibre", internet: "internet", "4g": "4G", "5g": "5G",
        satellite: "satellite", unknown: "undeclared link", wifi: "Wi-Fi", adsl: "ADSL",
        leo: "low-orbit satellite", geo: "geostationary satellite",
        iot_satellite: "satellite for machines" },
};

const kindName: Record<Lang, Record<string, string>> = {
  es: { "": "Equipos", atm: "Cajeros", payroll: "Servidor de nóminas", mail: "Servidor de correo",
        provider: "Proveedores" },
  en: { "": "Computers", atm: "Cash machines", payroll: "Payroll server", mail: "Mail server",
        provider: "Providers" },
};

// What a verdict's reason means, in plain words: what is going on, who holds it
// back and what to do. Codes come from twinlock.core.verdict and core.probe.
type Plain = { what: string; who: string; todo: string };

const plain: Record<Lang, Record<string, Plain>> = {
  es: {
    ok: { what: "Ya usa un candado nuevo, que resiste a los ordenadores cuánticos.", who: "Nadie.", todo: "Nada por ahora. Vigila que siga así." },
    server: { what: "Quien se conecta pide el candado nuevo, pero este servidor no lo acepta y usa el antiguo.", who: "El servidor.", todo: "Actualiza o configura el servidor para que acepte el intercambio postcuántico (por ejemplo X25519MLKEM768)." },
    client: { what: "Quien se conecta no pide el candado nuevo, así que se usa el antiguo.", who: "Los equipos que se conectan.", todo: "Actualiza los programas o equipos que se conectan. Suele llevar más tiempo que cambiar un servidor." },
    old_protocol: { what: "Usa una versión antigua del protocolo (TLS 1.2 o anterior), que no tiene candado nuevo.", who: "El protocolo: hay que cambiarlo entero.", todo: "Pasa el servicio a TLS 1.3 y después activa el intercambio postcuántico." },
    partial: { what: "Se vio solo una parte de la conexión.", who: "No se sabe: falta el principio de la conexión.", todo: "Captura otra vez desde el principio de la conexión." },
    mixed: { what: "Unas veces contesta con el candado nuevo y otras con el antiguo (por ejemplo, detrás de un balanceador).", who: "Alguno de los servidores que hay detrás.", todo: "Revisa todos los servidores detrás de esa dirección; basta uno antiguo." },
    failed: { what: "La conexión falla: el servidor la rechaza.", who: "El servidor, o algo en medio.", todo: "Mira qué rechaza antes de cambiar nada: puede que no entienda el candado nuevo." },
    no_answer: { what: "No llegó respuesta del servidor.", who: "No se sabe.", todo: "Mira si el servidor está en marcha y si algo en medio corta los mensajes grandes." },
    resumed: { what: "La conexión retomó una anterior, sin un intercambio nuevo.", who: "No se sabe.", todo: "Captura una conexión nueva para ver el candado." },
    unsupported: { what: "Usa algo que Twinlock aún no sabe leer.", who: "No se sabe.", todo: "Comprueba la configuración del servicio a mano." },
    invalid: { what: "La respuesta no tiene sentido.", who: "No se sabe.", todo: "Revisa el servidor y lo que haya en medio." },
    unstable: { what: "A veces no contesta.", who: "No se sabe.", todo: "Sondea otra vez." },
    not_tls: { what: "En ese puerto no contesta TLS.", who: "No aplica.", todo: "Revisa la lista de objetivos." },
    unresolved: { what: "El nombre no se pudo resolver.", who: "No se sabe.", todo: "Revisa el nombre en la lista de objetivos." },
  },
  en: {
    ok: { what: "It already uses a new lock, which resists quantum computers.", who: "Nobody.", todo: "Nothing for now. Keep an eye on it." },
    server: { what: "Whoever connects asks for the new lock, but this server does not accept it and uses the old one.", who: "The server.", todo: "Update or configure the server to accept the post-quantum key exchange (for example X25519MLKEM768)." },
    client: { what: "Whoever connects does not ask for the new lock, so the old one is used.", who: "The machines that connect.", todo: "Update the software or devices that connect. It usually takes longer than changing a server." },
    old_protocol: { what: "It uses an old version of the protocol (TLS 1.2 or older), which has no new lock.", who: "The protocol: it has to change as a whole.", todo: "Move the service to TLS 1.3, then turn on the post-quantum key exchange." },
    partial: { what: "Only part of the connection was seen.", who: "Not known: the start of the connection is missing.", todo: "Capture again from the start of the connection." },
    mixed: { what: "Sometimes it answers with the new lock and sometimes with the old one (behind a load balancer, for example).", who: "One of the servers behind it.", todo: "Check every server behind that address; one old one is enough." },
    failed: { what: "The connection fails: the server rejects it.", who: "The server, or something in between.", todo: "Find out what it rejects before changing anything: it may not understand the new lock." },
    no_answer: { what: "No answer came from the server.", who: "Not known.", todo: "Check that the server is running and that nothing in between drops large messages." },
    resumed: { what: "The connection resumed an earlier one, with no new exchange.", who: "Not known.", todo: "Capture a new connection to see the lock." },
    unsupported: { what: "It uses something Twinlock cannot read yet.", who: "Not known.", todo: "Check the service's configuration by hand." },
    invalid: { what: "The answer makes no sense.", who: "Not known.", todo: "Check the server and whatever is in between." },
    unstable: { what: "Sometimes it does not answer.", who: "Not known.", todo: "Probe again." },
    not_tls: { what: "Nothing speaks TLS on that port.", who: "Does not apply.", todo: "Check the targets list." },
    unresolved: { what: "The name could not be resolved.", who: "Not known.", todo: "Check the name in the targets list." },
  },
};

const ORDER = ["old_protocol", "client", "server", "mixed", "failed", "partial", "no_answer",
               "unstable", "invalid", "unsupported", "resumed", "not_tls", "unresolved", "ok"];

/** The reason that best explains a service: the hardest to fix first. */
export function mainReason(reasons: readonly string[]): string {
  return ORDER.find((r) => reasons.includes(r)) ?? reasons[0] ?? "no_answer";
}

export function explain(lang: Lang, reasons: readonly string[]): Plain {
  const table = plain[lang];
  return table[mainReason(reasons)] ?? (table.no_answer as Plain);
}

export function texts(lang: Lang): Texts {
  return lang === "es" ? (es as unknown as Texts) : en;
}

export type { Texts };
