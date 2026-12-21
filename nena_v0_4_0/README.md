# NENA v0.4.0 — exigences écrites du dépôt

Ce fichier recense les phrases déjà écrites dans ce dépôt au sujet de NENA, et seulement celles-là.
Aucune entrée, sortie, formule ou fonction qui n'y figure pas n'est implémentée.

**Statut :** ancrage de paquet. `STUB = True`. Aucun algorithme NENA n'est démontré.

`Document_Maitre.md` ne mentionne pas NENA. Il n'est pas modifié.

## Exigences écrites

| Id | Exigence écrite | Source |
| --- | --- | --- |
| IMP-01 | Le paquet importable s'appelle `nena_core` et son répertoire est `nena_v0_4_0/nena_core`. | `pyproject.toml:54`, `pyproject.toml:59`, `pyproject.toml:80`, `pyproject.toml:97` |
| IMP-02 | La version écrite de cette référence est `0.4.0`. | `nena_v0_4_0/nena_core/__init__.py:1`, `nena_v0_4_0/nena_core/__init__.py:16`, `.serena/memories/supela_canonical_architecture.md:25` |
| IMP-03 | Le module est un ancrage explicite. Il n'implémente pas d'algorithmes NENA et ne compte pas comme preuve d'implémentation. | `nena_v0_4_0/nena_core/__init__.py:4`, `nena_v0_4_0/nena_core/__init__.py:5`, `nena_v0_4_0/nena_core/__init__.py:7` |
| IMP-04 | `STUB = True` et `NOT_IMPLEMENTED = True`. | `nena_v0_4_0/nena_core/__init__.py:12`, `nena_v0_4_0/nena_core/__init__.py:13` |
| IMP-05 | `NENA_IMPLEMENTATION_PRESENT = False`. L'audit ignore ce drapeau s'il valait `True`. | `nena_v0_4_0/nena_core/__init__.py:14`, `supela_cert/emergence.py:454`, `supela_cert/emergence.py:455` |
| IMP-06 | Le dépôt décrit NENA comme une « reference NENA » / « Référence NENA v0.4.0 », sans autre définition. | `pyproject.toml:8`, `.serena/memories/supela_canonical_architecture.md:25` |
| IMP-07 | Le paquet est un module listé du cadre, à côté des scripts EOF, qui restent des scripts distincts. | `pyproject.toml:97`, `supela_config/README.md:70` |
| IMP-08 | `nena_v0_4_0` entre dans l'inventaire SBOM local et dans la liste de modules couverts par les émergences. | `supela_cert/gates.py:340`, `supela_cert/README.md:61`, `supela_cert/emergence.py:718` |
| IMP-09 | Tant que le paquet est un stub, EMG-06 a le score `0.0`, `included_in_bonus` faux, et la raison `nena_core_not_implemented`. | `supela_cert/emergence.py:726`, `supela_cert/emergence.py:728`, `supela_cert/emergence.py:729`, `supela_cert/emergence.py:731`, `supela_cert/emergence.py:736` |

Le crédit EMG-06, quand il existe, exige une preuve statique : un module autre que `__init__.py` dont une fonction ou une classe a un corps autre qu'une docstring, `pass`, `...` ou `raise NotImplementedError` (`supela_cert/emergence.py:452`, `supela_cert/emergence.py:453`). `STUB = True` ou `NOT_IMPLEMENTED = True` force l'absence de crédit (`supela_cert/emergence.py:454`, `supela_cert/emergence.py:470`). Cette règle dit quand l'audit compte une implémentation. Elle ne dit pas quel calcul NENA doit produire. Aucune fonction n'est ajoutée pour satisfaire cette règle.

Depuis `f3b3e822`, un test ne compte comme référence que s'il importe `nena_core` (`supela_cert/emergence.py:415`, `supela_cert/emergence.py:430`). Un commentaire ou une chaîne ne suffit pas. Cette clause d'import ne donne aucun crédit lorsque `STUB = True` : l'assignation force l'absence de crédit (`supela_cert/emergence.py:454`, `supela_cert/emergence.py:470`) avant la lecture des tests, qu'un test importe `nena_core` ou non. `tests/test_nena_spec.py` charge `nena_v0_4_0/nena_core/__init__.py` par `importlib.util.spec_from_file_location` et ne résout pas le paquet par `sys.path`.

La chaîne `def evaluate(state)` dans `tests/test_supela_cert.py:362` est une fixture de l'audit, écrite dans un répertoire temporaire. Ce n'est pas une interface NENA.

## Ce qui est dans le paquet

Le seul module est `nena_v0_4_0/nena_core/__init__.py`. Son corps est la docstring, puis exactement les quatre assignations `STUB`, `NOT_IMPLEMENTED`, `NENA_IMPLEMENTATION_PRESENT` et `__version__` (IMP-02, IMP-04, IMP-05). Il ne définit aucune fonction et aucune classe (IMP-03, ligne 7 du même fichier).

Aucune autre fonction ne peut citer une ligne qui l'exige : il n'y en a pas.

## Non spécifié / à formuler

Les documents lus (`nena_v0_4_0/`, `pyproject.toml`, `Document_Maitre.md`, `BINDER.md`, `supela_cert/emergence.py`, `supela_cert/README.md`, `supela_config/README.md`, `VALIDATEURS.md`, `.serena/memories/supela_canonical_architecture.md`, les tests et l'historique du fichier `__init__.py`) ne formulent aucun des points suivants. Ils restent non implémentés.

| Id | Non spécifié |
| --- | --- |
| NS-01 | Le développement du sigle NENA. Aucune phrase ne l'étend. |
| NS-02 | Les entrées : type, forme, unités, domaine. |
| NS-03 | Les sorties : type, forme, unités, domaine. |
| NS-04 | Les formules. |
| NS-05 | Les pas d'un algorithme, y compris EOF, PCA, Varimax ou toute autre méthode. |
| NS-06 | Les noms de fonctions ou de classes publics. `evaluate` n'apparaît que dans la fixture d'audit (`tests/test_supela_cert.py:362`). |
| NS-07 | Les tolérances numériques et les vecteurs de réponse connue d'un calcul NENA. |
| NS-08 | Le format de données qu'un calcul NENA lirait ou écrirait. |
| NS-09 | Une fonction NENA qui isolerait `h5py` ou `pyEOF`. La clé `summary` est `supela_cert/emergence.py:733`. La branche « implémentation présente » est `supela_cert/emergence.py:734` et `supela_cert/emergence.py:735` : elle vise toute la liste de modules sources et ne nomme ni fonction, ni argument, ni valeur de retour de `nena_core`. La branche stub est `supela_cert/emergence.py:736`. L'exclusion de `h5py` et `pyEOF` des dépendances de base est écrite dans `pyproject.toml:22`, `pyproject.toml:23` et `pyproject.toml:103`, pas comme interface de `nena_core`. |
| NS-10 | Les erreurs, les effets de bord et les contraintes de déterminisme propres à NENA. |
| NS-11 | Le contenu d'une implémentation de référence vendue avec le dépôt. Le fichier introduit par `29c42f8d` disait que cette implémentation n'est pas vendue ici. Le fichier courant dit encore qu'il n'implémente pas les algorithmes NENA (`nena_v0_4_0/nena_core/__init__.py:5`). |
| NS-12 | Une preuve matérielle, un niveau 3, ou un score que NENA devrait émettre. |

## Non démontré (NOT DEMONSTRATED)

- Tout résultat numérique d'un calcul NENA.
- Le score EMG-06 `0.95`, le statut `PARTIAL_HARDWARE_PENDING`, et l'inclusion d'EMG-06 dans le bonus de non-compromission. L'état écrit pour le stub est `NOT_IMPLEMENTED_STUB`, score `0.0`, raison `nena_core_not_implemented` (`supela_cert/emergence.py:726`, `supela_cert/emergence.py:731`, `supela_cert/emergence.py:736`).
- Une implémentation de référence présente dans le dépôt (NS-11).
- Un statut NENA dans `Document_Maitre.md` : ce document ne nomme pas NENA.

## Correspondance avec les tests

| Id | Test |
| --- | --- |
| IMP-01 | `test_package_path_matches_package_dir`, `test_anchor_is_loaded_from_its_file`, `test_import_nena_core_resolves_through_package_dir` |
| IMP-02 | `test_version_is_documented_string` |
| IMP-03 | `test_no_function_or_class_is_defined` |
| IMP-04 | `test_stub_flags_are_true` |
| IMP-05 | `test_self_declared_flag_is_false` |
| IMP-06 | `test_contract_rows_bind_id_wording_and_sources` |
| IMP-07 | `test_contract_rows_bind_id_wording_and_sources` |
| IMP-08 | `test_contract_rows_bind_id_wording_and_sources` |
| IMP-09 | `test_emg06_stays_excluded_while_the_anchor_is_a_stub`, `test_stub_blocks_credit_despite_an_importing_test` |
| NS-01 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-02 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-03 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-04 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-05 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-06 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-07 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-08 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-09 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-10 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-11 | `test_contract_rows_bind_id_wording_and_sources` |
| NS-12 | `test_contract_rows_bind_id_wording_and_sources` |
| NOT DEMONSTRATED | `test_master_document_does_not_state_a_nena_status`, `test_emg06_stays_excluded_while_the_anchor_is_a_stub` |

## Règle 4

- **Statut :** `DRAFT`.
- **Preuves :** les lignes citées ci-dessus, et `tests/test_nena_spec.py`.
- **Contexte temporel :** `2026-12-09`.
- **Conditions de révision :** une spécification écrite des entrées, des sorties et des formules (NS-02, NS-03, NS-04). Tant que ces trois points restent non formulés, aucune fonction de calcul n'est ajoutée et `STUB` reste `True`.
- **Mode d'archivage :** `local-git-sha256-k3`.
