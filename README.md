# LabFlow

LabFlow egy teljesen lokálisan futó, Podman-konténeres Python pipeline labor PDF-ek feldolgozására. A projekt PDF-ekből szöveget nyer ki, laborértékeket próbál felismerni, egységes CSV-ket készít, majd egy szerver nélkül megnyitható interaktív Plotly HTML grafikont generál.

## Adatvédelem

- Minden feldolgozás lokálisan történik.
- Nincs cloud API, online AI, online OCR vagy külső feltöltés.
- A konténer az aktuális projektmappát mountolja `/work` alá.
- A bemenet az `input/pdf/`, a kimenet az `output/` mappában van.

## Mappastruktúra

```text
.
├── Containerfile
├── run.sh
├── README.md
├── requirements.txt
├── input/pdf/
├── output/text/
├── config/test_aliases.yml
├── config/test_groups.yml
└── src/
```

## Futtatás

1. Tedd a PDF-eket az `input/pdf/` mappába.
2. Futtasd:

```bash
./run.sh
```

A script felépíti a `labflow:local` Podman image-et, ha még nem létezik, majd `--rm` módban lefuttatja a teljes pipeline-t.

## Kimenetek

- `output/text/*.txt`: PDF-enként kinyert nyers szöveg.
- `output/labs_raw.csv`: nyersen felismert laborrekordok.
- `output/labs_clean.csv`: normalizált laborrekordok.
- `output/medications.csv`: ambulánslapokból kinyert pajzsmirigy-gyógyszeradagok.
- `output/model_training_dataset.csv`: időrendbe rendezett, modell-tanításhoz előkészített tábla.
- `output/review.csv`: bizonytalan, ismeretlen vagy hibásan feldolgozható sorok.
- `output/labs_interactive.html`: interaktív grafikon, böngészőben közvetlenül megnyitható. Tartalmaz egyedi labor-idősorokat, összesített nézetet, pajzsmirigy-panelt, tematikus tabokat, gyógyszeradag-idősort, dark mode-ot és évszakos sávokat.

## Vizsgálatnevek bővítése

Új aliasokat a `config/test_aliases.yml` fájlban tudsz hozzáadni. Példa:

```yaml
TSH:
  - TSH
  - sTSH
  - Thyreoidea stimuláló hormon
```

A bal oldali kulcs lesz a normalizált `test_key`, a lista elemei pedig azok a nevek, amelyekre a parser figyel.

## Vizsgálatcsoportok bővítése

A dashboard tematikus tabjait a `config/test_groups.yml` fájl vezérli. Egy csoporthoz több normalizált `test_key` adható meg:

```yaml
Pajzsmirigy:
  - TSH
  - FT4
  - FT3
```

Csak azok a csoportok jelennek meg a HTML-ben, amelyekhez ténylegesen van adat.

## Gyógyszeradatok

A pipeline megpróbálja az ambulánslapok szövegéből kinyerni a pajzsmirigy-gyógyszer adagolását. Kezeli az olyan váltott napi adagokat is, mint például `150/150/175`, és ezekhez átlagos napi dózist is számol. Ha egy ambulánslapon szerepel gyógyszer, de a dózis nem értelmezhető megbízhatóan, az adat a `TODO` jelzéssel kerül a `output/medications.csv` fájlba.

## Modell-tanítás előkészítése

A `output/model_training_dataset.csv` egy későbbi, lokálisan tanítható modellhez készült bemeneti tábla. Sorai labor-dátumokhoz tartoznak, oszlopai többek között:

- normalizált laborértékek `lab_...` oszlopokban,
- évszak,
- utolsó ismert pajzsmirigy-gyógyszeradag,
- következő ismert TSH érték (`next_tsh`) és az addig eltelt napok száma.

Ez még nem diagnosztikai vagy terápiás modell, csak auditálható adat-előkészítés. A gyógyszer- vagy TSH-jóslást csak külön validációval, lokálisan és óvatosan érdemes ráépíteni.

## Megjegyzések

Az első verzió OCR nélkül dolgozik, ezért szkennelt PDF-ekhez később lokális OCR réteg szükséges. A parser szándékosan óvatos: ha egy ismert vizsgálatnevet lát, de az érték nem parse-olható megbízhatóan, a sort `review.csv` fájlba teszi.
