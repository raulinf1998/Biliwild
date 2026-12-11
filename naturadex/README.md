# Bilizoo

Diario y catálogo personal de fauna con una interfaz inspirada en la referencia visual proporcionada. La ilustración principal y las fotografías se suben manualmente por el usuario; Bilizoo no genera ni descarga imágenes de animales.

## Despliegue
```bash
docker compose up -d --build
```
Abre `http://IP_DEL_LXC:8080`. Los datos y las imágenes se guardan en el volumen Docker `naturadex_data` (se conserva el nombre interno para mantener instalaciones existentes).

## Funciones actuales
Catálogo de especies, búsqueda, fichas, subida manual de ilustración principal y fotografías personales, fecha/lugar/coordenadas del primer avistamiento, rareza editable, mapa personal, álbum y exportación JSON. Diseño adaptable a móvil.

## Pendiente
La versión inicial aún no integra eBird/GBIF, rareza calculada automáticamente, distribución estacional, objetivos/logros ni sincronización offline de escrituras. Se recomienda usarla solo detrás de Tailscale: todavía no incorpora autenticación.
