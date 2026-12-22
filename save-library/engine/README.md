# Save Library — engine bundle

This folder is a **modified redistribution** of Save Garage’s feature-engine Python modules for use with the GTA VI Save Library docs and sample save. It is **not** the official Save Garage application, and NotHGM does not make, check, or support this bundle.

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)

## Licence

- `LICENSE` — GNU GPL v3  
- `NOTICE` — GPL §7 additional terms (attribution, modified-version marking, no trademark/fundraising misuse of Save Garage / NotHGM names)

Anyone who conveys this material must keep `LICENSE`, `NOTICE`, and the attribution line above.

## What this is / isn’t

| This bundle | Official Save Garage |
|-------------|----------------------|
| Feature modules (`*.py`) for `read` / `apply` on a decrypted SARC | Full desktop app + UI + updater |
| For library / research / local apply scripts | Official releases only at GitHub releases (signed) |

PS5 Data Transfer upload/download is **out of scope** here.

## Use with this library

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))  # notes/save-library/engine
import featurelib as fl, collectibles2, activities2, savedit
```

Sample save: `../sample-save/SARC0000` — reference blob, **read only**. Apply on a copy in a new folder.

## Support the upstream (request, not a licence term)

https://savegarage.dev/support
