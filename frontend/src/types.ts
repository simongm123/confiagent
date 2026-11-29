// Formas que devuelve la API (backend/confiagent/servicios y api).

export type Perfil = "agencia" | "freelancer";

export type Destino = { tipo: "belotag" | "red_1" | "red_2"; valor: string };

export type Consumo = { total: number; costo_usd: number; tope: number };

export type Resumen = {
  fecha: string;
  agencia: string;
  moneda: string;
  saldo: string;
  por_pagar: string;
  libre: string;
  gastado_mes: string;
  limite_por_pago: string | null;
  presupuesto_mes: string | null;
  consumo: Consumo;
  ia_disponible: boolean;
  perfil?: Perfil;
  freelancer_disponible?: boolean;
};

export type Contrafactual = {
  texto: string;
  estado_resultante: string;
  limite_por_pago: string | null;
  presupuesto_mes: string | null;
  verificado: boolean;
};

export type TarjetaPago = {
  tipo: "pago";
  propuesta_id: string;
  estado: "lista" | "por_verificar" | "frenada";
  motivos: { codigo: string; texto: string }[];
  beneficiario: string | null;
  numero: string | null;
  monto: string | null;
  comision: string | null;
  total: string | null;
  destino: Destino | null;
  destino_registrado: Destino | null;
  saldo_despues: string | null;
  vence?: string;
  minutos_vigencia?: number;
  contrafactual?: Contrafactual | null;
  ejemplo?: boolean;
};

export type ParPrecio = { par: string; bid: string; ask: string; spread: string };

export type PreciosBelo = {
  fuente: string;
  disponible: boolean;
  actualizado: string | null;
  pares: Record<string, ParPrecio>;
};

export type EventoAuditoria = {
  id: number;
  fecha: string;
  accion: string;
  detalle: string;
  hash: string;
  hash_previo: string;
};

export type BitacoraData = {
  integra: boolean;
  total: number;
  cabeza: string | null;
  eventos: EventoAuditoria[];
};

export type TarjetaPropuesta = {
  tipo: "ingreso" | "regla" | "proveedor";
  propuesta_id: string;
  texto: string;
  alerta?: string;
};
export type Proveedor = { nombre: string; destino: Destino; dominio_correo: string; pagos: number };
export type ProveedorNuevo = {
  nombre: string;
  destino_tipo: Destino["tipo"];
  destino_valor: string;
  dominio_correo: string;
};

export type TarjetaTexto = { tipo: "aviso" | "resumen" | "movimientos"; texto: string };

export type Tarjeta = TarjetaPago | TarjetaPropuesta | TarjetaTexto;

export type RespuestaChat = { texto: string; tarjetas: Tarjeta[]; tokens: number; consumo: Consumo };

export type Movimiento = {
  id: number;
  fecha: string;
  tipo: "apertura" | "ingreso" | "pago";
  contraparte: string;
  numero: string | null;
  monto: string;
  comision: string;
  saldo: string;
};

export type Ejemplo = { id: string; nombre: string; texto: string };

export type ProyectoPlan = {
  id?: number;
  cliente: string;
  nombre: string;
  monto: string;
  fecha_cobro: string;
  estado?: "pendiente" | "cobrado";
  estado_fecha?: "vencido" | "hoy" | "proximo" | "al_dia" | "cobrado";
  dias?: number;
};

export type GastoFijoPlan = {
  id?: number;
  nombre: string;
  monto: string;
  dia_mes: number;
  destino_tipo: "belotag" | "red_1" | "red_2";
  destino_valor: string;
};

export type MetaPlan = {
  id?: number;
  nombre: string;
  objetivo: string;
  ahorrado: string;
  porcentaje_ingreso: number;
};

export type PlanFreelancer = {
  configurado: boolean;
  hoy: string;
  saldo: string;
  origen_saldo: string;
  nota_saldo: string;
  tasa_cop: ParPrecio | null;
  resumen: {
    por_cobrar: string;
    vencido: string;
    cantidad_vencidos: number;
    gastos_fijos: string;
    ahorro_acumulado: string;
    ahorro_objetivo: string;
    libre_real: string;
  };
  proyectos: ProyectoPlan[];
  gastos: GastoFijoPlan[];
  metas: MetaPlan[];
};

export type PlanFreelancerEntrada = {
  proyectos: ProyectoPlan[];
  gastos: GastoFijoPlan[];
  metas: MetaPlan[];
};

export type Mensaje =
  | { id: number; de: "persona"; texto: string }
  | { id: number; de: "agente"; texto?: string; tarjetas: Tarjeta[]; tokens?: number };
