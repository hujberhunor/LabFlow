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
├── output/plots/
├── config/test_aliases.yml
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
- `output/review.csv`: bizonytalan, ismeretlen vagy hibásan feldolgozható sorok.
- `output/labs_interactive.html`: interaktív grafikon, böngészőben közvetlenül megnyitható.

## Vizsgálatnevek bővítése

Új aliasokat a `config/test_aliases.yml` fájlban tudsz hozzáadni. Példa:

```yaml
TSH:
  - TSH
  - sTSH
  - Thyreoidea stimuláló hormon
```

A bal oldali kulcs lesz a normalizált `test_key`, a lista elemei pedig azok a nevek, amelyekre a parser figyel.

## Gyógyszerek későbbi hozzáadása

Az első verzió nem ismer fel gyógyszereket automatikusan. Később érdemes egy külön kézi CSV-t bevezetni például `input/medications.csv` néven ilyen mezőkkel: `start_date`, `end_date`, `name`, `dose`, `note`. A Plotly grafikon ezután kiegészíthető függőleges sávokkal vagy annotációkkal.

## Megjegyzések

Az első verzió OCR nélkül dolgozik, ezért szkennelt PDF-ekhez később lokális OCR réteg szükséges. A parser szándékosan óvatos: ha egy ismert vizsgálatnevet lát, de az érték nem parse-olható megbízhatóan, a sort `review.csv` fájlba teszi.
