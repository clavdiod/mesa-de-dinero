// Calculadora de ONs (29/12): con un monto, cuántos nominales comprás, cuánto cobrás y cuándo. Funciones puras, sin pantalla.
// La lámina mínima manda: nominales = múltiplo del mínimo. Los flujos vienen cada 100 nominales.
const COMISION_ON = 0.006;  // ~0,6% de compra, la misma que usa el resto de la sección
function calcularON(x, monto) {
  const lam = x.lamina_minima || 1, unidad = (x.precio / 100) * (1 + COMISION_ON);
  const minimo = lam * unidad;  // plata que hace falta para el mínimo, con comisión
  const nominales = monto > 0 ? Math.floor(monto / unidad / lam + 1e-9) * lam : 0;
  const pagos = (x.cronograma || []).map((f) => ({ fecha: f.fecha, renta: nominales * f.renta / 100, amortizacion: nominales * f.amortizacion / 100,
    total: nominales * f.total / 100, a_definir: !!f.a_definir }));
  return { nominales, minimo, alcanza: nominales > 0, costo: nominales * unidad, sobra: monto - nominales * unidad, pagos };
}
// Suma los cobros de los próximos 12 meses desde "desde" (AAAA-MM-DD, fecha de liquidación)
function cobros12m(pagos, desde) {
  const hasta = `${+desde.slice(0, 4) + 1}${desde.slice(4)}`;
  return pagos.filter((p) => p.fecha > desde && p.fecha <= hasta);
}
// Reparte el monto en partes iguales entre las elegidas y junta los cobros por mes
function calendarioON(elegidas, monto, desde) {
  const parte = elegidas.length ? monto / elegidas.length : 0, meses = {}, det = [];
  for (const x of elegidas) {
    const c = calcularON(x, parte); det.push({ ticker: x.ticker, ...c });
    for (const p of cobros12m(c.pagos, desde)) if (p.total > 0) {
      const m = (meses[p.fecha.slice(0, 7)] ??= { total: 0, de: [] }); m.total += p.total; m.de.push(`${x.ticker} ${p.fecha.slice(8, 10)}/${p.fecha.slice(5, 7)}`);
    }
  }
  return { parte, det, meses: Object.entries(meses).sort(([a], [b]) => a.localeCompare(b)).map(([mes, v]) => ({ mes, ...v })) };
}
if (typeof module !== "undefined") module.exports = { calcularON, cobros12m, calendarioON };
