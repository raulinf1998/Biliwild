# Bilizoo

Diario personal de fauna con árbol de descubrimientos, fichas individuales, catálogo, mapa, álbum y progreso.

## Despliegue
```bash
docker compose up -d --build
```
Abre `http://IP_DEL_LXC:8080`. Los datos y las imágenes se guardan en el volumen Docker `naturadex_data`, conservado para instalaciones anteriores.

## Funciones
- Árbol de descubrimientos: cada especie registrada aparece como una imagen sobre las ramas. Las imágenes son exclusivamente las que sube manualmente el usuario.
- Ficha completa al seleccionar una especie, con ilustración, fotografías, datos y notas.
- Catálogo, búsqueda, mapa de observaciones, álbum y exportación JSON.
- Objetivos personales y logros por número y diversidad de especies.
- Consulta de taxonomía y registros de presencia por país/mes mediante la API pública de GBIF.

## Pendiente de integración
- eBird: requiere una clave API del usuario.
- Rareza automática regional/global: no se asigna todavía; la rareza permanece editable. No se debe confundir el número de registros de GBIF con abundancia o rareza real.
- Mapas estacionales detallados: la consulta GBIF muestra meses con registros, no un mapa fenológico validado.
- Sincronización offline de escrituras entre dispositivos: todavía no implementada; los objetivos personales actuales se guardan en el almacenamiento local del navegador.
- Autenticación: no incluida. Mantener el acceso limitado a Tailscale.
