# Brackenlane Knowledge Base

[![Read in English](docs/images/button-english.svg)](README.md)

Eine Frage an interne Firmendokumente stellen und die Antwort mit der genauen Seite bekommen, von der sie stammt. Alles
läuft auf einem einzigen Computer: das Sprachmodell, die Suche und die Datenbank. Kein Text verlässt ihn.

Brackenlane ist eine erfundene Softwarefirma mit 180 Beschäftigten. Die 28 PDFs wurden für dieses Projekt geschrieben:
Richtlinien, Anleitungen für Deployments, ein Bericht über einen Vorfall und Gehaltsbänder. Dokumente, Fragen und
Oberfläche sind auf Englisch.

![Ein Entwickler fragt, ob ein Rollback eine Genehmigung braucht. Der zitierte Abschnitt ist im PDF markiert.](docs/images/answer-with-source.png)

## Was es kann

- **Zeigt die Quelle.** Der Code prüft jeden Quellenverweis. Ein Klick öffnet die PDF-Seite mit der markierten Stelle.
- **Beachtet die Rolle.** Employee, HR und Software Engineer dürfen unterschiedliche Dokumente lesen. Der Filter ist Teil
  der SQL-Abfrage, deshalb erreicht gesperrter Text das Sprachmodell nie.
- **Unterscheidet Alt und Neu.** Eine ersetzte Richtlinie wird nur für Fragen zu ihrer Zeit benutzt.
- **Sagt, wenn es nichts findet**, statt zu raten.
- **Versteht Anschlussfragen** wie „What did we change after that?“.
- **Macht den Weg sichtbar.** Der Inspector zeigt jeden Abschnitt, den das Modell bekommen hat, seinen Platz in der Suche und
  alle Zeiten.

![Der Inspector zeigt, wie eine Anschlussfrage verstanden wurde und welche Abschnitte das Modell bekommen hat.](docs/images/how-an-answer-was-found.png)

## So funktioniert es

```mermaid
flowchart LR
    Q[Frage und Rolle] --> F[Anschlussfrage<br>vervollständigen]
    F --> S[Suche in PostgreSQL<br>mit Rollen- und Zeitfilter]
    S -->|30 Abschnitte| R[Reranking-Modell<br>sortiert sie]
    R -->|die besten 10| L[Lokales Sprachmodell]
    L --> C[Quellen prüfen]
    C --> A[Antwort mit PDF-Seiten]
```

Das Verfahren heißt Retrieval-Augmented Generation (RAG). Es ist ohne Framework geschrieben, in rund 2.000 Zeilen Python.
Einzelheiten stehen in der [Architektur](docs/ARCHITECTURE.md), die Gründe in
[zehn Entscheidungsprotokollen](docs/decisions/) (beide auf Englisch).

## Ergebnisse

Für die letzte Messung wurden 30 Fragen benutzt, die während der ganzen Entwicklung beiseitelagen und nur einmal gestellt
wurden. 24 davon brauchen zusammen 28 Abschnitte. Für die anderen 6 gibt es keine Antwort, die die Rolle lesen darf.

| | Ergebnis | Warum |
|---|---:|---|
| Benötigter Abschnitt unter den ersten fünf | 27 von 28 | Eine Frage wurde für eine Frage zur Vergangenheit gehalten |
| Richtige und vollständige Antworten | 21 von 30 | 6 sind teilweise richtig, 3 falsch. In 8 dieser 9 Fälle lag dem Modell der richtige Text vor |
| „Nicht gefunden“, wenn es keine Antwort gibt | 6 von 6 | Das Modell darf nur die Abschnitte benutzen, die es bekommt |
| Quellen, die ihren Satz belegen | 54 von 61 | Die Seite gibt es immer, aber manchmal sagt sie weniger als der Satz |
| Gesperrte Abschnitte, die das Modell erreicht haben | 0 | Die Datenbank filtert sie heraus, nicht der Prompt |
| Zeit bis zum ersten Wort, Median | 0,8 s | Alle Modelle passen zusammen auf die Grafikkarte |

Zwei KI-Modelle haben die Antworten getrennt bewertet, und die niedrigere Note zählt. Ein Mensch hat sie nicht bewertet.
Alle Fragen, Antworten, Noten und Fehler stehen in [eval/experiments](eval/experiments/README.md).

## Wie es entstanden ist

Jeder Schritt begann mit einem Problem, und nicht jede Idee hat funktioniert.

| Schritt | Problem | Was getan wurde | Was herauskam |
|---|---|---|---|
| Dokumente | Einzeln geschriebene Texte widersprechen sich leicht | Alle Zahlen kommen aus einer Datei, und Tests suchen sie in den fertigen PDFs | Eine unabhängige Prüfung fand trotzdem Widersprüche. Sie wurden korrigiert |
| Sprachmodell | Ein Modell mit 9B Parametern passt nicht in 8 GB und brauchte einmal 6 Sekunden bis zum ersten Wort | [Drei Modelle verglichen](eval/llm_selection/README.md) | Das 4B-Modell passt vollständig und bekam mit kleinem Vorsprung die besten Noten |
| Suche | Nur 19 von 24 benötigten Abschnitten unter den ersten fünf, einer zu wenig für das Ziel | [Zwei Embedding-Modelle verglichen](eval/search/README.md), hier gleich gut | Es blieb bei einem Textstück pro Abschnitt. Weitere Ideen folgten später mit mehr Fragen |
| Antworten | Das Modell vermischte alte und aktuelle Richtlinien | [Alte Dokumente werden nur für Fragen zu ihrer Zeit durchsucht](docs/decisions/0008-old-documents-only-for-their-time.md) | Die Verwechslungen sind weg, aber weiterhin 15 von 20 Antworten richtig. Ziel: 16 |
| Wiederholbarkeit | Dieselbe Frage bekam verschiedene Antworten | Ollama passte die Batch-Größe an den freien Speicher an. Jetzt ist sie fest | Zwei Durchläufe mit 20 identischen Antworten |
| Sicherheit | Wegen einer Anweisung in einem PDF forderte das Modell dazu auf, ein Passwort zu verschicken | Regeln im Prompt halfen nicht. [Verdächtige Absätze werden vor dem Indexieren zurückgehalten](docs/decisions/0007-hold-back-hidden-instructions.md) | Keiner von 4 Angriffen wirkt, aber 3 von 16 neuen kommen durch die Prüfung |
| Anschlussfragen | Mit „And in Lisbon?“ kann eine Suche nichts anfangen | [Das Modell vervollständigt die Frage zuerst](docs/decisions/0009-complete-follow-up-questions.md) | Abschnitt bei 9 statt 6 von 10 Fragen gefunden |
| Bessere Suche | 10 von 74 benötigten Abschnitten lagen nicht unter den ersten fünf | [Textlängen, Stichwortsuche und Reranking verglichen](eval/experiments/README.md), nach einer vorher festgelegten Regel | Nur Reranking bestand: 71 statt 64 Abschnitte, 53 statt 51 von 70 Antworten |
| Letzte Prüfung | Gilt der Gewinn auch für neue Fragen? | Die 30 beiseitegelegten Fragen | **Nein.** Die Suche lag schon ohne Reranking bei 27 von 28, es gab nichts zu gewinnen |

## Was noch schiefgeht und warum

- **Etwa ein Viertel der Antworten hat einen Fehler**: 26 von 100 in beiden Fragensätzen zusammen. Bei 24 davon hatte das
  Modell alle nötigen Abschnitte. Der schwache Teil ist das kleine Sprachmodell: Es ergänzt ein falsches Detail oder liest
  eine Tabelle falsch. Auf die Frage, ob 72.000 € in einem Band von 53.000 bis 64.000 € liegen, sagte es Ja und erklärte
  dann, dass es nicht so ist. Ein größeres Modell passt nicht in 8 GB.
- **Der Nutzen des Rerankings ist nicht bewiesen.** Es half nur bei den Fragen aus der Entwicklung. Es bleibt, weil es nur
  0,2 Sekunden kostet, aber ein fairer Test braucht neue und schwerere Fragen.
- **Versteckte Anweisungen können durchkommen.** Ein Sprachmodell macht die Prüfung, und zwischen einer Regel für
  Beschäftigte und einer Anweisung an eine KI gibt es keine scharfe Grenze.
- **Die Zeit einer Frage erkennen feste Regeln.** „What was the limit in January?“ ohne Jahr wird aus der aktuellen
  Richtlinie beantwortet. Das Modell zu fragen wäre langsamer, und auch das kann schiefgehen.
- **Eine vervollständigte Anschlussfrage kann ein Detail verlieren**, in 3 von 10 Fällen. Das kleine Modell kürzt die Frage zu
  stark.
- **Es gibt keine Anmeldung.** Die Rolle ist frei wählbar, weil dies eine lokale Demo ist. Der Server speichert sie, deshalb
  kann eine Frage keine andere Rolle vortäuschen. Ein echtes System würde sie aus der Firmenanmeldung übernehmen.

Mehr dazu im [Projektstatus](docs/PROJECT_STATUS.md) (auf Englisch).

## Starten

Getestet unter Ubuntu 24.04 mit einer NVIDIA RTX 3070 (8 GB) und 16 GB Arbeitsspeicher. Die drei Modelle brauchen etwa
4,8 GB Grafikspeicher und 4,6 GB auf der Festplatte.

Voraussetzungen sind Docker, [uv](https://docs.astral.sh/uv/), Node.js ab Version 22.12 und
[Ollama](https://ollama.com/download).

1. `.env.example` nach `.env` kopieren und ein eigenes Datenbankpasswort eintragen.
2. Ollama mit `OLLAMA_NO_CLOUD=1` starten, damit es nur lokale Modelle benutzen kann. Bei höchstens 16 GB Arbeitsspeicher
   auch `LLAMA_ARG_CACHE_RAM=0` setzen, sonst belegt es bis zu 8 GB für alte Prompts.
3. Die Modelle herunterladen:

   ```bash
   ollama pull qwen3.5:4b-q4_K_M
   ollama pull qwen3-embedding:0.6b
   make reranker
   ```

4. Die Bibliotheken installieren, die Datenbank starten und die Dokumente indexieren. Das Indexieren dauert beim ersten Mal
   zwei bis vier Minuten, weil das Modell jeden Absatz auf versteckte Anweisungen prüft. Darf das eigene Konto Docker nicht
   direkt benutzen, hilft `make db DOCKER="sudo docker"`.

   ```bash
   make setup
   make db
   make index
   ```

5. `make backend` und `make frontend` in zwei Terminals ausführen und <http://127.0.0.1:5173> öffnen.

Nach einer Aktualisierung des Codes einmal `make schema` ausführen. Der Befehl ergänzt neue Spalten in der Datenbank.

| Befehl | Was er tut |
|---|---|
| `make ask Q="How many vacation days do I get?" ROLE=hr` | Fragt im Terminal. Rollen: `employee`, `hr`, `engineer` |
| `make test`, `make lint` | Tests und Codeprüfung, laufen auch in GitHub Actions |
| `make measure-search`, `make measure-answers`, `make measure-follow-ups`, `make compare-search` | Wiederholen die Messungen |
| `make review` | Zeigt die zurückgehaltenen Absätze |

## Technik

Python und FastAPI, PostgreSQL mit pgvector, React und TypeScript, Ollama. Die Modelle sind Qwen3.5 4B, Qwen3-Embedding 0.6B
und bge-reranker-v2-m3, alle unter der Lizenz Apache 2.0. Es wurde nichts gekauft, und es gibt keine bezahlten Dienste.

Der Code steht unter der [MIT-Lizenz](LICENSE). Der [Datensatz](docs/DATASET.md) ist erfunden, und seine Richtlinien sind keine
Rechtsberatung.
