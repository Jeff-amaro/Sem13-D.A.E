# Evidencias del laboratorio (Semana 13 - Carrito con IA)

Repositorio: https://github.com/Jeff-amaro/Sem13-D.A.E.git

## Paso 1 - Entorno
- `python -m venv .venv`, `pip install -r requirements.txt`, `python manage.py migrate`, `python manage.py seed_shop` -> "Catálogo cargado: 8 productos."
- Reglas: dinero Decimal con ROUND_HALF_UP; precio del catálogo; stock revalidado al pagar; un cupón por carrito (reemplaza).
- `python manage.py test`: `Ran 67 tests ... FAILED (failures=2, errors=67)`. Solo pasan las 7 pruebas de auditoría no-replay (audit_cart no usa el carrito).

## Paso 2 - Lectura
- Carrito usa catálogo de datos puros (domain.Product) para ser testeable sin BD; `_qty` guarda sku->cantidad; precio siempre del catálogo.
- `impl.py` elige módulo según `SHOP_MODE` (team/ai/solutions).

## Paso 3 - add, remove, lines
- Implementados en `shop/cart_team.py`. `python manage.py test shop.tests.test_lines` -> `Ran 15 tests ... OK`.
- `remove` borra la línea al llegar a 0 para no dejar cantidades negativas (el total sumaría negativos).

## Paso 4 - Stock y checkout
- `add` cuenta lo ya en carrito + lo nuevo; `checkout` revalida stock, baja existencias, vacía carrito y devuelve resumen.
- `python manage.py test shop.tests.test_stock` -> `Ran 10 tests ... OK`.
- Revalidar evita sobrevender si otro cliente compró entre add y checkout (condición de carrera).

## Paso 5 - Float vs Decimal
- `0.1 + 0.2` = `0.30000000000000004`
- `Decimal("0.1") + Decimal("0.2")` = `Decimal('0.3')`
- `round(0.845, 2)` = `0.84`
- `Decimal("0.845").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` = `Decimal('0.85')`
- Float no puede representar 0.845 en binario; la tienda usa ROUND_HALF_UP.

## Paso 6 - Totales
- `subtotal`, `discount`, `igv`, `total`, `summary` con Decimal y `money`. `test_totals` -> OK.
- Mousepad + BIENVENIDA10: subtotal 8.45, descuento 0.85, IGV 1.37, total 8.97 (coincide con la prueba).

## Paso 7 - Cupones
- `apply_coupon`: trim + upper, desconocido -> InvalidCoupon, reemplaza (no acumula).
- `test_coupons` -> OK. Doble clic no duplica el descuento.

## Paso 8 - add_from_payload
- Valida dict con sku string; ignora price. `test_api` -> `Ran 14 tests ... OK`.

## Paso 9 - API manual
- POST /api/cart/items/ {"sku":"MOU-01","qty":2} -> 201, total 94.16
- POST /api/cart/coupon/ {"code":"BIENVENIDA10"} -> discount 7.98, total 84.75
- POST /api/cart/checkout/ {} -> 201, stock MOU-01 20->18
- `python manage.py test` -> `Ran 67 tests ... OK`

## Paso 10 - Duelo
- `duelo`: team 67 pasa / 0 falla; ai 49 pasa / 18 falla.
- `duelo --modo ai`: 18 pruebas fallan (agrupadas por archivo: test_api 7, test_audit 1, test_coupons 2, test_lines 1, test_stock 5, test_totals 6).

## Paso 11 - Clasificación de los 5 fallos de cart_ai
| # | Tema | Archivo:línea | Prueba | Causa | ¿A mano? |
|---|---|---|---|---|---|
| 1 | Redondeo con flotantes | cart_ai.py:14,17-18,83-108 | test_totals, audit REPLAY_MISMATCH (06-redondeo) | dinero en float + round() banker's, IGV=0.18 float | Sí, diferencias de céntimo |
| 2 | Precio del cliente | cart_ai.py:45,53,136-139 | test_api price | add acepta price y add_from_payload lo pasa | No (solo API) - FALLO DE SEGURIDAD |
| 3 | Stock no cuenta lo agregado | cart_ai.py:50-51 | test_stock | valida solo qty, no current+qty | Sí, agregar en dos pasos |
| 4 | Cantidad negativa al quitar | cart_ai.py:63-66 | test_lines | resta sin tope a cero | Sí, quitar de más |
| 5 | Descuento acumulado | cart_ai.py:31,77-95 | test_coupons, test_api | _coupons lista y _discount suma todos | Sí, doble clic |

## Paso 12 - Cuatro preguntas de revisión (cart_ai original)
1. ¿Todo Decimal? NO - IGV=0.18 float, _money usa round(), _subtotal/_discount usan float (líneas 14,17-18,83-84).
2. ¿Servidor única fuente del precio? NO - add acepta price y add_from_payload lo pasa (líneas 45,53,139).
3. ¿Reglas de cantidad/existencias con cualquier secuencia? NO - stock no suma lo ya agregado (50-51), remove puede negativo (63-66).
4. ¿Repetir acción da mismo resultado? NO - apply_coupon acumula (77-81, 86-95).

## Paso 13 - Arreglo de cart_ai (commits por fallo)
- Baseline: 18 fallas.
- Fix remove (<=0): 16 fallas.
- Fix stock (current+qty): 12 fallas.
- Fix cupón (reemplaza): 9 fallas.
- Fix precio (solo catálogo): 7 fallas.
- Fix Decimal + checkout revalida: 0 fallas.

## Paso 14 - audit_cart (SHOP_MODE=ai)
- 01-correcto: OK.
- 02-precio-del-cliente: PRICE_MISMATCH + TOTAL_MISMATCH (precio del cliente).
- 03-stock: OVER_STOCK (existencias).
- 04-cantidad-negativa: BAD_QTY + TOTAL_MISMATCH (cantidad negativa).
- 05-cupon-doble: MULTIPLE_COUPONS + TOTAL_MISMATCH (cupón doble).
- 06-redondeo: TOTAL_MISMATCH discount (redondeo float).
- Con --replay: 03 y 04 -> REPLAY_REJECTED (implementación rechaza correctamente).
- TOTAL_MISMATCH = el carrito declara mal; REPLAY_MISMATCH = la implementación calcula mal.

## Paso 15 - audit --json --strict
- Salida JSON con mode, carts[].ok, carts[].findings[].code/detail. Exit code 1 con --strict si hay hallazgos.
- La auditoría avisa después del cobro; las reglas del servidor impiden antes.

## Paso 16 - Compuerta
- `gate --modo ai` antes de arreglos: RECHAZAR (exit 1), 49/18, 4/6 carritos.
- `gate --modo ai` después: ACEPTAR (exit 0), 67/0, 6/6.
- `gate` (team): ACEPTAR (exit 0).
- Carts 03 y 04 deben ser rechazados (OVER_STOCK, BAD_QTY ∈ MUST_REJECT). El fallo de precio no lo detecta el replay (ambos usan precio del catálogo) sino las pruebas y PRICE_MISMATCH.
- Con --json: leer verdict, tests.failing, carts[].result.

## Paso 17 - Agente bajo AGENTS.md
- Cambio rechazado por la compuerta: quitar el conteo de stock en add (`if qty > product.stock` en vez de `current+qty`) -> gate RECHAZAR (exit 1), 4 pruebas fallan.
- Cambio aceptado por gate pero rechazado por pregunta de revisión: leer `price` de la petición (sin usarlo) -> gate ACEPTAR (exit 0) pero viola la pregunta 2 (servidor única fuente del precio).

## Paso 18 - Tabla de uso de IA
| Pedido | Respuesta | Aceptado | Decidió |
|---|---|---|---|
| Implementar add/remove/lines en cart_team.py | Código con validación int>=1, stock, orden de inserción | Sí | test_lines verde |
| Implementar stock/checkout | Revalidación de stock, baja existencias, vacía carrito | Sí | test_stock verde |
| Implementar totales/cupones | Decimal + money, cupón reemplaza | Sí | test_totals/test_coupons verdes |
| Implementar add_from_payload | Validación dict+sku string, ignora price | Sí | test_api verde |
| Clasificar 5 fallos de cart_ai | Tabla con línea, prueba, causa | Sí | revisión manual |
| Arreglar cart_ai fallo por fallo | 5 commits, 18->0 fallas | Sí | gate exit 0 |
| Cambio propuesto: no contar stock en add | Diff de 1 línea | No | gate exit 1 |
| Cambio propuesto: leer price (sin usar) | Diff de 2 líneas | No | pregunta de revisión 2 |
