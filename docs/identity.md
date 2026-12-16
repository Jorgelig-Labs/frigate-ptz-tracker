# Identidad por sub_label (Frigate 0.18)

Objetivo: que el tracker distinga **individuos** (una mascota concreta, una placa, una persona registrada con
opt-in) sin meter un modelo en el lazo de control. Frigate hace la clasificación; el tracker solo lee el
`sub_label` del evento (MQTT `frigate/events` → `after.sub_label`, `null` | `"nombre"` | `["nombre", score]`).

## 1. Frigate

```yaml
semantic_search:
  enabled: true
  model_size: small        # CPU basta (CPU Intel de 4 núcleos, p. ej. i5-7300HQ)
classification:
  custom:
    mascotas:
      enabled: true
      name: mascotas
      threshold: 0.8
      save_attempts: 200
      object_config:
        objects: [dog]
        classification_type: sub_label
```
Tras activar semantic search por primera vez, reindexa los eventos existentes (puerto interno, sin auth):
```bash
docker exec <contenedor-frigate> curl -s -X PUT http://127.0.0.1:5000/api/reindex
```

## 2. Dataset (herramientas genéricas, sin rutas de ninguna casa)

```bash
# recortes de Frigate (fuera del repo: son imágenes privadas)
python3 tools/identity/extract_crops.py --api http://127.0.0.1:5000 --labels dog --since-hours 240 --out /tmp/crops
# agrupar candidatos (deps opcionales: torch torchvision scikit-learn pillow numpy; CPU)
python3 tools/identity/cluster_embeddings.py --crops /tmp/crops --out /tmp/crops/clusters.json --threshold dog=0.45
# revisa los clusters a ojo y nómbralos en un mapping propio (fuera del repo)
echo '{"dog": {"1": "clase_a", "2": "clase_b", "3": "none"}}' > /tmp/mapping.json
python3 tools/identity/export_dataset.py --clusters /tmp/crops/clusters.json --crops /tmp/crops \
    --mapping /tmp/mapping.json --dest <frigate-storage>/clips/mascotas/dataset --keep-none
```
Estructura que espera Frigate: `/media/frigate/clips/<modelo>/dataset/<clase>/*.jpg`. Entrena desde la UI
(Classification). Incluye una clase `none` (fondo / otros individuos).

### Entrenar en la UI de Frigate

1. *Clasificación → modelo → Entrenar*: asigna los recortes de `train/` a cada clase.
2. El botón *Entrenar modelo* sigue deshabilitado mientras todas las clases estén vacías; hacen falta imágenes en al
   menos 2 clases (el código de Frigate falla con "Need at least 2 classes"). Apunta a ~20–30 por clase y no
   etiquetes recortes borrosos, cortados o con varios animales.
3. Con pocas imágenes, las clases parecidas (p. ej. dos animales de pelaje similar) se confunden; corrige los nombres
   erróneos en detecciones nuevas y vuelve a entrenar.

## 3. Tracker

```json
"targets": [
  {"label": "dog", "priority": 1, "identity": ["clase_a"]},
  {"label": "cat", "priority": 0}
]
```
* `identity` = **preferir**: entre objetivos de la misma prioridad gana el identificado.
* `identity_required: true` = **solo** ese individuo (el resto de ese label se ignora).
* Los nombres de clase son tuyos: viven en `<sitio>/tracker.json`, nunca en este repo.
* El notifier añade el `sub_label` al pie del clip.

## Límites
* Una mascota sin `sub_label` (clasificación por debajo de `threshold`, o aún no evaluada) sigue siendo un `dog`
  anónimo: con `identity_required` no se seguirá hasta que Frigate lo clasifique.
* El censo sigue contando simultáneos; con identidad estable se podría contar individuos (pendiente).
