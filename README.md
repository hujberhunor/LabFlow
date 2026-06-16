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
├── input/validated/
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
- `output/validation_ui.html`: lokális validáló felület laborokhoz, gyógyszerekhez és review sorokhoz.
- `output/model_training_dataset_draft.csv`: parserből készült, nem validált előnézeti modell-tábla.
- `output/model_training_dataset.csv`: csak kézzel validált adatokból készült modell-tábla.
- `output/anonymized_model_training_dataset.csv`: Colabhoz vagy külső tanításhoz előkészített, relatív dátumos, anonimizált modell-tábla.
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

## Kézi validálás

A `output/validation_ui.html` böngészőben megnyitható, szerver nélkül működő validáló felület. A labor- és gyógyszersorok szerkeszthetők, majd `valid`, `javított` vagy `elutasított` státuszt kaphatnak.

### Validálási workflow

1. Futtasd a pipeline-t:

```bash
./run.sh
```

2. Nyisd meg böngészőben:

```text
output/validation_ui.html
```

3. A `Laborok` tabon nézd át a dátumot, `test_key` mezőt, értéket, mértékegységet és referencia-tartományt. A `raw_line` az eredeti szövegrész, ebből tudod ellenőrizni, hogy a parser jól olvasott-e.

4. A `Gyógyszerek` tabon nézd át a gyógyszer nevét, a `dose_values` mezőt, az átlagos napi adagot és a dózis-sémát. Váltott adag esetén a `dose_values` maradhat például `150/150/175`, az `avg_daily_dose` pedig ennek az átlaga.

5. A `Review` tabon azok a sorok vannak, amelyeket a parser nem tudott magabiztosan feldolgozni. Ezekből nem lesz automatikusan modelladat, de a `validation_note` mezőbe beírhatod, hogy milyen alias, parser-javítás vagy kézi pótlás kellene.

### Státuszok

- `nincs átnézve`: alapállapot. A sor nem kerül bele a validált modellbemenetbe.
- `valid`: a parser jól találta el az adatot, nem kellett módosítani. Akkor használd, ha a dátum, vizsgálatnév, érték, egység és referencia is rendben van.
- `javított`: a sor eredetileg hasznos volt, de valamit átírtál rajta. Például rossz egység, rosszul normalizált `test_key`, hiányzó referencia, vagy pontatlan gyógyszeradag. Labor- és gyógyszersor szerkesztésekor a felület automatikusan `javított` státuszra állítja a sort.
- `elutasított`: a sor téves, duplikált, félreparse-olt, nem releváns, vagy nem tudod megbízhatóan ellenőrizni. Ez nem kerül bele a modellbemenetbe.

### Webes szerkesztés

A táblákban a legtöbb cella közvetlenül szerkeszthető. Az oszlopfejlécekre kattintva rendezni tudsz, például a `Gyógyszerek` tabon a `date` oszlop időrendbe teszi az adagolási sorokat. Ugyanarra a fejlécre újra kattintva megfordul a sorrend.

A `source_file`, `raw_line` és `confidence` mezők csak ellenőrzési célra vannak, ezeket nem érdemes átírni. A módosításokat a böngésző `localStorage` tárolja, ezért ugyanabban a böngészőben újranyitva megmaradhatnak, de a tartós, pipeline által használt verzió mindig az exportált CSV.

Validálás után exportáld a felületről ezeket a fájlokat:

- `validated_labs.csv`
- `validated_medications.csv`

Tedd őket az `input/validated/` mappába, majd futtasd újra:

```bash
./run.sh
```

A `output/model_training_dataset.csv` kizárólag a `valid` és `javított` sorokból készül. A `nincs átnézve` és `elutasított` sorok nem kerülnek bele a modellbemenetbe.

Az `input/validated/` mappa tartalma gitignore alatt van, ezért a validált egészségügyi CSV-k sem kerülnek fel GitHubra.

Ha új PDF-eket adsz hozzá vagy javul a parser, futtasd újra a pipeline-t, majd nyisd meg az új `validation_ui.html` fájlt. A korábbi validált CSV-ket érdemes megtartani az `input/validated/` mappában, de ha ugyanazt az adatot újra validálod, exportáld újra a két validált CSV-t.

## Modell-tanítás előkészítése

A `output/model_training_dataset.csv` egy későbbi, lokálisan tanítható modellhez készült bemeneti tábla. Csak kézzel validált sorokból készül, oszlopai többek között:

- normalizált laborértékek `lab_...` oszlopokban,
- évszak,
- utolsó ismert pajzsmirigy-gyógyszeradag,
- következő ismert TSH érték (`next_tsh`) és az addig eltelt napok száma.

Ez még nem diagnosztikai vagy terápiás modell, csak auditálható adat-előkészítés. A gyógyszer- vagy TSH-jóslást csak külön validációval, lokálisan és óvatosan érdemes ráépíteni.

## Anonimizált export

A `output/anonymized_model_training_dataset.csv` nem tartalmaz forrásfájlnevet, nyers szövegsort vagy abszolút dátumot. A dátumok relatív nap-indexként szerepelnek, például `date_day_index`.

Külső környezetbe, például Google Colabba ezt az anonimizált fájlt érdemes feltölteni, nem a `labs_clean.csv`, `medications.csv`, `review.csv` vagy `validation_ui.html` fájlokat.

## Megjegyzések

Az első verzió OCR nélkül dolgozik, ezért szkennelt PDF-ekhez később lokális OCR réteg szükséges. A parser szándékosan óvatos: ha egy ismert vizsgálatnevet lát, de az érték nem parse-olható megbízhatóan, a sort `review.csv` fájlba teszi.
