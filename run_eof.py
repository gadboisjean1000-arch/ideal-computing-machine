import pathlib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA

# ----------------------------------------------------------------------
# 1️⃣ Chargement des données
# ----------------------------------------------------------------------
# Exemple : un fichier CSV où chaque ligne représente une observation
# (temps) et chaque colonne une variable spatiale (ex. grille 1‑D).
data_path = pathlib.Path("data/temperature_series.csv")

if not data_path.is_file():
    raise FileNotFoundError(f"Fichier de données introuvable : {data_path}")

# Lecture avec pandas → DataFrame → tableau NumPy  (temps × espace)
df = pd.read_csv(data_path)
# Vérifiez le format : chaque colonne = une station / grille, chaque ligne = un instant
print("Dimensions du tableau :", df.shape)          # (nt, nx)

# Convertir en tableau float64, centre‑réduction éventuelle
X = df.values.astype(np.float64)

# ----------------------------------------------------------------------
# 2️⃣ Normalisation (facultatif)
# ----------------------------------------------------------------------
# Souvent on retire la moyenne temporelle de chaque point spatial
X_mean = np.mean(X, axis=0, keepdims=True)   # moyenne sur le temps
X_anom = X - X_mean                           # anomalies
# Si vous ne voulez pas de centrage, utilisez simplement X_anom = X

# ----------------------------------------------------------------------
# 3) Construction de l'analyse EOF (PCA scikit-learn)
# ----------------------------------------------------------------------
# L'EOF est la PCA de la matrice de covariance, appliquee sur (temps x espace).


# ----------------------------------------------------------------------
# 4️⃣ Calcul des modes EOF
# ----------------------------------------------------------------------
n_modes = 5                         # nombre de modes à extraire
pca = PCA(n_components=n_modes)     # centrage déjà fait (anomalies)
pcs = pca.fit_transform(X_anom)               # (temps, n_modes)
# components_ a la forme (n_modes, espace) ; on transpose pour obtenir
# (espace, n_modes), compatible avec l'indexation eofs[:, i-1] plus bas.
eofs = pca.components_.T                       # (espace, n_modes)
eigenvalues = pca.explained_variance_          # valeurs propres
pc_var = pca.explained_variance_ratio_         # fraction de variance expliquée

print("\nValeurs propres (fraction de variance expliquée) :")
for i, var in enumerate(pc_var, 1):
    print(f"  Mode {i:02d} : {var*100:.2f}%")

# ----------------------------------------------------------------------
# 5️⃣ Visualisation rapide des premiers modes
# ----------------------------------------------------------------------
fig, axes = plt.subplots(n_modes, 1, figsize=(8, 2 * n_modes), sharex=True)

for i, ax in enumerate(axes, 1):
    ax.plot(eofs[:, i-1], label=f"Mode {i}")
    ax.set_ylabel("Amplitude")
    ax.legend(loc="upper right")
    ax.grid(True)

axes[-1].set_xlabel("Index spatial (ex. colonne du CSV)")
plt.suptitle("EOF – 5 premiers modes")
plt.tight_layout(rect=[0, 0, 1, 0.96])
plt.show()

# ---------------------------------------------------------------
# Enregistrement optionnel des résultats (décommenter si besoin)
# ---------------------------------------------------------------
# import h5py
# out_path = pathlib.Path("results/eof_output.h5")
# out_path.parent.mkdir(parents=True, exist_ok=True)
# with h5py.File(out_path, "w") as f:
#     f.create_dataset("eofs", data=eofs)
#     f.create_dataset("pcs", data=pcs)
#     f.create_dataset("eigenvalues", data=eigenvalues)
#     f.create_dataset("explained_variance", data=pc_var)
# print(f"Résultats écrits dans {out_path}")
