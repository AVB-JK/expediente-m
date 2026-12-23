# Expediente M · simulador de mercado competitivo

Aplicación para estudiar un mercado competitivo con empresas y consumidores definidos a mano: demanda y oferta
agregadas, equilibrio y excedentes, costes de cada empresa (CMg, CVMe, CMe) y el efecto de impuestos, subvenciones,
precios máximos y mínimos y cuotas, paso a paso.

## Usarla en tu ordenador

Con Python 3.12 o posterior, desde esta carpeta:

```
python -m pip install -r requirements.txt
python -m streamlit run simulador_mercado/app.py
```

Para saltar la portada, añade `?intro=0` a la dirección; para el tema claro, `?tema=claro`.

## Publicarla en Streamlit Community Cloud

El archivo principal es `simulador_mercado/app.py`. Las librerías están en `requirements.txt`, con las versiones
exactas con las que se ha probado; el tema, en `simulador_mercado/.streamlit/config.toml`.

## Supuestos

- Competencia perfecta: cada empresa produce donde p = CMg, por encima de su umbral. A corto plazo produce si
  p ≥ mín CVMe; a largo plazo, si p ≥ mín CMe.
- Con un precio máximo hay racionamiento eficiente: compran quienes más valoran el bien. Con
  excedente de oferta, producen las empresas de menor coste.
- Excedente total = EC + EP + saldo del Estado. La pérdida se mide frente al mismo mercado sin medidas.
