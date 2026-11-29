// Formas que devuelve la API (backend/confiagent/servicios y api).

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
  ejemplo?: boolean;
};

export type TarjetaPropuesta = { tipo: "ingreso" | "regla"; propuesta_id: string; texto: string };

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

export type Mensaje =
  | { id: number; de: "persona"; texto: string }
  | { id: number; de: "agente"; texto?: string; tarjetas: Tarjeta[]; tokens?: number };
