# Bilizoo

Tu zoológico personal y Pokédex de fauna, centrado en aves. MVP para Docker en un LXC de Proxmox.

## Despliegue
```bash
docker compose up -d --build
```
Abre `http://IP_DEL_LXC:8080`. Los datos y las imágenes se guardan en el volumen Docker `naturadex_data` (se mantiene ese nombre interno para conservar instalaciones anteriores).

## Funciones
Catálogo de especies, búsqueda, fichas, subida de ilustración principal y fotos personales, fecha/lugar/coordenadas del primer avistamiento, rareza editable, mapa personal, álbum, modo oscuro y exportación JSON.

## Pendiente
La versión inicial aún no integra eBird/GBIF, rareza calculada automáticamente, distribución estacional, objetivos/logros ni sincronización offline de escrituras. Se recomienda usarla solo detrás de Tailscale: todavía no incorpora autenticación.
