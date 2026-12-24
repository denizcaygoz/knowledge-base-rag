<details name="language" open>
<summary>English</summary>
<a id="english"></a>

# Brackenlane Knowledge Base <a href="#user-content-deutsch"><img align="right" src="docs/images/button-deutsch.svg" alt="Deutsch"></a> <a href="#user-content-english"><img align="right" src="docs/images/button-english-active.svg" alt="English"></a>

![Demo: an employee asks whether 24 December costs a vacation day, reads the answer and opens the cited section in the PDF.](docs/images/demo.webp)

Ask internal company documents a question and get an answer with the exact page it comes from. Everything runs on one
computer: the language model, the search and the database. No text leaves it.

Brackenlane is a fictional software company with 180 employees. Its 28 PDFs were written for this project: policies,
deployment guides, an incident report, salary bands.

![An employee asks whether 24 December costs a vacation day. The cited section is marked in the PDF.](docs/images/answer-with-source.png)

## What it does

- **Shows its source.** Every citation is checked in code and opens the PDF page with the passage marked.
- **Respects the role.** Employee, HR and Software Engineer may read different documents. The filter is part of the SQL
  query, so restricted text never reaches the language model.
- **Knows old from new.** A replaced policy is used only for questions about its time.
- **Says when it finds nothing** instead of guessing.
- **Understands follow-up questions** such as "How much time do I have for that?".
- **Explains itself.** The Inspector shows every passage the model received, its place in the search and all times.

![The Inspector shows how a follow-up question was understood and which passages the model received.](docs/images/how-an-answer-was-found.png)

## How it works

```mermaid
flowchart LR
    Q[Question and role] --> F[Complete a follow-up]
    F --> S[Search in PostgreSQL<br>with role and time filter]
    S -->|30 passages| R[Reranking model<br>orders them]
    R -->|best 10| L[Local language model]
    L --> C[Check the citations]
    C --> A[Answer with PDF pages]
```

This is retrieval-augmented generation (RAG), written without a framework in about 2,000 lines of Python. The details
are in [the architecture](docs/ARCHITECTURE.md), the reasons in [ten decision records](docs/decisions/).

## Results

The final measurement used 30 questions that were kept aside during the whole development and used once. 24 of them need
28 passages, the other 6 have no answer that the role may read.

| | Result | Why |
|---|---:|---|
| Needed passage among the first five | 27 of 28 | One question was mistaken for one about the past |
| Correct and complete answers | 21 of 30 | 6 are partly right and 3 wrong. In 8 of these 9 cases the model had the right text |
| "Not found" when there is no answer | 6 of 6 | The model may only use the passages it gets |
| Citations that support their sentence | 54 of 61 | The page is always real, but sometimes says less than the sentence |
| Restricted passages that reached the model | 0 | The database filters them, not the prompt |
| Time to the first word, median | 0.8 s | All models fit on the graphics card together |

Two AI models graded the answers separately, and the lower grade counts. No person graded them. All questions, answers,
grades and failed cases are in [eval/experiments](eval/experiments/README.md).

## How it was built

Every step began with a problem, and not every idea worked.

| Step | Problem | What was done | What came out |
|---|---|---|---|
| Documents | Separately written texts easily contradict each other | All numbers come from one file, and tests look for them in the finished PDFs | An independent reading still found contradictions, which were corrected |
| Language model | A 9B model does not fit into 8 GB and once needed 6 seconds for the first word | [Three models compared](eval/llm_selection/README.md) | The 4B model fits completely and got the best grades, by a small margin |
| Search | Only 19 of 24 needed passages among the first five, one short of the target | [Two embedding models compared](eval/search/README.md), equal on this point | Kept one passage per section and tested more ideas later, with more questions |
| Answers | The model mixed old and current policies | [Old documents are searched only for questions about their time](docs/decisions/0008-old-documents-only-for-their-time.md) | The mix-ups are gone, but still 15 of 20 answers correct. Target: 16 |
| Repeatability | The same question gave different answers | Ollama changed its batch size with the free memory, so the size is now fixed | Two runs with 20 identical answers |
| Security | An instruction inside a PDF made the model tell the reader to send a password | Rules in the prompt failed, so [suspicious paragraphs are held back before indexing](docs/decisions/0007-hold-back-hidden-instructions.md) | None of 4 attacks has an effect, but 3 of 16 new ones pass the check |
| Follow-ups | "And in Lisbon?" means nothing to a search | [The model completes the question first](docs/decisions/0009-complete-follow-up-questions.md) | Passage found for 9 of 10 instead of 6 of 10 |
| Better search | 10 of 74 needed passages were not among the first five | [Chunk sizes, keyword search and reranking compared](eval/experiments/README.md) by a rule fixed before | Only reranking passed: 71 instead of 64 passages, 53 instead of 51 of 70 answers |
| Final check | Does the gain hold for new questions? | The 30 questions kept aside | **No.** The search was already at 27 of 28 without reranking, so there was nothing to gain |

## What still goes wrong, and why

- **About a quarter of the answers have a flaw**: 26 of 100 in both question sets together. For 24 of them the model had
  every passage it needed. The weak part is the small language model: it adds a wrong detail or misreads a table. Asked whether
  €72,000 is inside a band of €53,000 to €64,000, it said yes and then explained that it is not. A larger model does not
  fit into 8 GB.
- **The use of reranking is not proven.** It helped only with the questions used for the development. It stays because
  it costs 0.2 seconds, but a fair test needs new and harder questions.
- **Hidden instructions can get through.** A language model does the check, and there is no sharp line between a rule for
  employees and an instruction for an AI.
- **The time of a question is read by fixed rules.** "What was the limit in January?", without a year, gets the current
  policy. Asking the model would be slower and can fail too.
- **A completed follow-up can lose a detail**, in 3 of 10 cases. The small model shortens the question too much.
- **There is no login.** You choose a role, because this is a local demo. The server stores the role, so a
  question cannot claim another one. A real system would take it from the company login.

More in the [project status](docs/PROJECT_STATUS.md).

## Run it

Tested on Ubuntu 24.04 with an NVIDIA RTX 3070 (8 GB) and 16 GB of memory. The three models need about 4.8 GB of video
memory and 4.6 GB of disk space.

You need Docker, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or newer and [Ollama](https://ollama.com/download).

1. Copy `.env.example` to `.env` and set a database password of your choice.
2. Start Ollama with `OLLAMA_NO_CLOUD=1`, so that it can only use local models. With 16 GB of memory or less, also set
   `LLAMA_ARG_CACHE_RAM=0`, otherwise it may use 8 GB for old prompts.
3. Download the models:

   ```bash
   ollama pull qwen3.5:4b-q4_K_M
   ollama pull qwen3-embedding:0.6b
   make reranker
   ```

4. Install the libraries, start the database and index the documents. Indexing takes two to four minutes the first time,
   because the model checks every paragraph for hidden instructions. Add `DOCKER="sudo docker"` to `make db` if your
   account may not use Docker directly.

   ```bash
   make setup
   make db
   make index
   ```

5. Run `make backend` and `make frontend` in two terminals and open <http://127.0.0.1:5173>.

After an update of the code, run `make schema` once. It adds new columns to the database.

| Command | What it does |
|---|---|
| `make ask Q="How many vacation days do I get?" ROLE=hr` | Asks in the terminal. Roles: `employee`, `hr`, `engineer` |
| `make test`, `make lint` | Tests and code checks, also run by GitHub Actions |
| `make measure-search`, `make measure-answers`, `make measure-follow-ups`, `make compare-search` | Repeat the measurements |
| `make review` | Shows the paragraphs that were held back |

## Built with

Python and FastAPI, PostgreSQL with pgvector, React and TypeScript, Ollama. The models are Qwen3.5 4B, Qwen3-Embedding
0.6B and bge-reranker-v2-m3, all under the Apache 2.0 licence. There were no purchases and no paid services.

The code is under the [MIT licence](LICENSE). The [dataset](docs/DATASET.md) is fictional, and its policies are not legal
advice.

</details>

<details name="language">
<summary>Deutsch</summary>
<a id="deutsch"></a>

# Brackenlane Knowledge Base <a href="#user-content-deutsch"><img align="right" src="docs/images/button-deutsch-active.svg" alt="Deutsch"></a> <a href="#user-content-english"><img align="right" src="docs/images/button-english.svg" alt="English"></a>

![Demo: Jemand aus der Belegschaft fragt, ob der 24. Dezember einen Urlaubstag kostet, liest die Antwort und öffnet den zitierten Abschnitt im PDF.](docs/images/demo.webp)

Eine Frage an interne Firmendokumente stellen und die Antwort mit der genauen Seite bekommen, von der sie stammt. Alles
läuft auf einem einzigen Computer: das Sprachmodell, die Suche und die Datenbank. Kein Text verlässt ihn.

Brackenlane ist eine erfundene Softwarefirma mit 180 Beschäftigten. Die 28 PDFs wurden für dieses Projekt geschrieben:
Richtlinien, Anleitungen für Deployments, ein Bericht über einen Vorfall und Gehaltsbänder. Dokumente, Fragen und
Oberfläche sind auf Englisch.

![Eine Frage aus der Belegschaft: Kostet der 24. Dezember einen Urlaubstag? Der zitierte Abschnitt ist im PDF markiert.](docs/images/answer-with-source.png)

## Was es kann

- **Zeigt die Quelle.** Der Code prüft jeden Quellenverweis. Ein Klick öffnet die PDF-Seite mit der markierten Stelle.
- **Beachtet die Rolle.** Employee, HR und Software Engineer dürfen unterschiedliche Dokumente lesen. Der Filter ist Teil
  der SQL-Abfrage, deshalb erreicht gesperrter Text das Sprachmodell nie.
- **Unterscheidet Alt und Neu.** Eine ersetzte Richtlinie wird nur für Fragen zu ihrer Zeit benutzt.
- **Sagt, wenn es nichts findet**, statt zu raten.
- **Versteht Anschlussfragen** wie „How much time do I have for that?“.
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

</details>
