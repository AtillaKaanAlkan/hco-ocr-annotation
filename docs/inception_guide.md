# Annotating the HCO texts in INCEpTION

This guide covers the whole path: installing INCEpTION, setting up the project, importing the text files produced by the notebook, annotating, and exporting the results.

Parts 1 to 4 are for whoever runs the server and manages the project. Students can go straight to **part 5, Annotating**.

Written for INCEpTION 42.4. Menus move a little between versions. If something is not where this guide says, the [official user guide](https://inception-project.github.io/documentation/) is the reference.

1. [Installing INCEpTION](#1-installing-inception)
2. [Creating the project and the annotation layers](#2-creating-the-project-and-the-annotation-layers)
3. [Importing the documents](#3-importing-the-documents)
4. [Adding the students and distributing the work](#4-adding-the-students-and-distributing-the-work)
5. [Annotating](#5-annotating)
6. [Curation and agreement](#6-curation-and-agreement)
7. [Exporting the annotations](#7-exporting-the-annotations)

---

## 1. Installing INCEpTION

INCEpTION is a web application. It runs on one machine, and everyone uses it through their browser. For a class, install it **once on a server** and give each student an account. Installing it on your own laptop is fine for trying it out, but then nobody else can reach it.

### 1.1 On a server, with Docker (recommended for the class)

Create a folder for the data first. Without it, everything is stored inside the container and is lost when the container is deleted.

```bash
mkdir -p /srv/inception

docker run -d --name inception \
    --restart unless-stopped \
    -v /srv/inception:/export \
    -p 8080:8080 \
    ghcr.io/inception-project/inception:42.4
```

* `-v /srv/inception:/export` keeps projects, documents and annotations in `/srv/inception` on the host.
* `-p 8080:8080` makes INCEpTION available at `http://<server>:8080`.
* Logs: `docker logs inception`. Stop: `docker stop inception`. Start again: `docker start inception` (not `docker run`, which would try to create a second container).

By default INCEpTION uses an embedded database. That is enough for a class project. The admin guide recommends MariaDB for heavier use.

If the server is reachable from outside Harvard's network, put it behind HTTPS (a reverse proxy such as nginx or Caddy) so passwords are not sent in clear text. The [admin guide](https://inception-project.github.io/documentation/) has ready-made configurations. Check with your IT team before opening a port.

### 1.2 On your own computer (to try it out)

* **Windows / macOS:** download the `.msi` or `.dmg` installer from the [downloads page](https://inception-project.github.io/downloads/). The installer includes Java. Start INCEpTION like any application; it opens in your browser.
* **Linux, or any system with Java 21+:** download `inception-app-standalone-42.4.jar` and run

  ```bash
  java -jar inception-app-standalone-42.4.jar
  ```

  then open <http://localhost:8080>. Java 21 or newer is required. With an older Java, startup fails with an `UnsupportedClassVersionError`.

### 1.3 First login and user accounts

The first time you open INCEpTION, it asks you to choose a password for the **admin** user. Log in as `admin` with that password.

Create one account per student: **Administration** (button in the top-right corner) → **Users** → **Create**. Enter a username and a password, keep the role `ROLE_USER`, and **Save**. Send each student their username and password, and ask them to change the password at first login.

Do not share the admin account. Students only need an ordinary account.

---

## 2. Creating the project and the annotation layers

From the start page, click **Create new project**. The dialog offers templates ("Entity annotation" and others): they are good for a first look at INCEpTION, but they come with example documents and layers we do not want. For the real project, create an empty one, give it a name (e.g. `HCO labor`), and save. Everything below happens in the project **Settings** (left sidebar of the project dashboard).

### 2.1 What we set up, and why

INCEpTION calls each kind of annotation a **layer**. We use two layers:

| Layer | Type | What it marks | Feature |
|---|---|---|---|
| `Entity` | Span | a piece of text: a name, a group of people, an instrument... | `category` (PERSON, GROUP, ...) |
| `EntityRelation` | Relation | an arrow from one entity to another | `label` (SAME_AS, PERFORMED, ...) |

**Coreference is done with relations, not with the built-in Coreference layer.** When "he" or "Gaposchkin" refers back to "Sergei I. Gaposchkin", we annotate the mention as an entity and draw a `SAME_AS` arrow to the earlier mention. INCEpTION's built-in Coreference layer is a *chain* layer, and INCEpTION cannot compute inter-annotator agreement on chain layers, only on span and relation layers. With relations, we can measure how consistent the annotators are on coreference too. The full chains are easy to rebuild afterwards by following the arrows.

> The categories and labels below are **examples**, to show the mechanics. Replace them with the lists from the project's annotation guidelines before the students start.

### 2.2 The tagsets (lists of allowed values)

**Settings → Tagsets → Create tagset.**

1. Name: `Entity categories`. Leave *Annotators may add new tags* **unchecked**: everyone must use the same list. Save.
2. **Create tag** for each value, with a one-line description. The description appears when annotators hover over the tag, so make it useful. For example:

   | Tag | Description |
   |---|---|
   | `PERSON` | A named individual, or a pronoun or description referring to one ("Miss Cannon", "she", "the observer") |
   | `GROUP` | An unnamed group of people who did work ("the computers", "the assistants") |
   | `ORGANIZATION` | An institution ("Harvard College Observatory", "Mount Wilson") |
   | `INSTRUMENT` | A telescope, camera or other equipment ("the Bruce telescope", "11-foot Einstein Camera") |
   | `WORK` | A task or its product ("the measurements", "the reductions", "the catalogue") |

3. Create a second tagset, `Relation labels`, the same way, e.g.:

   | Tag | Description |
   |---|---|
   | `SAME_AS` | Coreference: this mention refers to the same entity as an earlier one. Arrow from the later mention to the earlier one. |
   | `PERFORMED` | A person or group did a task. Arrow from the PERSON/GROUP to the WORK. |
   | `MEMBER_OF` | A person belongs to a group or an organization. |
   | `USED` | A task was done with an instrument. Arrow from the WORK to the INSTRUMENT. |

### 2.3 The `Entity` span layer

**Settings → Layers → Create.**

* Layer name: `Entity`. Type: **Span**. Save.
* Behaviors:
  * **Granularity:** *Token-level*. Selections snap to whole words, so two annotators who select "Peters" and "Peters," end up with the same span.
  * **Overlap:** *No overlap*, to keep things simple at first. If the guidelines require nested entities (a person's name inside an organization's name), switch to *Any overlap*.
  * **Allow crossing sentence boundary:** **checked**. INCEpTION splits sentences automatically, and it sometimes cuts after an initial ("C. H. F." | "Peters"). Without this option, such a name cannot be annotated as one span.
  * Save the layer.
* Feature: **New feature**.
  * Type: *Primitive: String*. Name: `category` (lowercase, no spaces: this name is used in the exported files).
  * Tagset: `Entity categories`.
  * Save the feature.

### 2.4 The `EntityRelation` relation layer

**Settings → Layers → Create.**

* Layer name: `EntityRelation`. Type: **Relation**. **Attach to layer:** `Entity`. Save.
* Behaviors: check **Allow crossing sentence boundary** (a pronoun and its antecedent are often in different sentences). Set **Render mode** to *When selected* if the arrows clutter the screen.
* Feature: **New feature**, type *Primitive: String*, name `label`, tagset `Relation labels`. Save.

INCEpTION allows only one relation layer per span layer, which is why all relation labels, including `SAME_AS`, live in the same layer.

### 2.5 Clean up the layer list

If other layers are enabled in the project (Named Entity, POS, etc.), select each one in **Settings → Layers** and uncheck **Enabled**. Layers cannot be deleted, only disabled. Students then only see `Entity` and `EntityRelation`.

Optional: in the `category` feature, you can give each tag a key binding (e.g. `1` for PERSON, `2` for GROUP). Annotators then select the text and press the key instead of using the menu.

### 2.6 Before going further

Create a test document (any short `.txt`), annotate a few entities and relations as admin, and export it (part 7). Check that the result contains what you expect. Changing layers after the students have started is possible but messy.

---

## 3. Importing the documents

The documents are the `.txt` files from `data/text/`, one per PDF, produced by the notebook (`notebooks/01_ocr_with_olmocr.ipynb`) or by `scripts/prepare_for_inception.py`.

**The text must be final before import.** INCEpTION stores annotations as character positions in the text. Correct OCR errors in the `.txt` files *before* importing. Once annotation has started, the text cannot be changed.

**Settings → Documents:**

1. Click the folder icon in **Files to import**, and select the `.txt` files (several at once is fine).
2. **Format:** *Plain text*. Not "one sentence per line": our files have one paragraph per line, and INCEpTION should detect the sentences itself.
3. **Import.**

Each document is named after its file, so after the bibcode (`1934BHarO.896....3S.txt`).

---

## 4. Adding the students and distributing the work

### 4.1 Adding users to the project

**Settings → Users:** click the **Add users** field, choose the students, then **Add**. They are added as *annotators*. To make someone a curator (the TF, or a student who reviews the others), click their name and tick **Curator** in the *Permissions* pane.

### 4.2 Who annotates what

Each document should be annotated by **two students independently**. That is the only way to measure agreement and to catch errors. **Settings → Workload** offers two modes:

* **Dynamic assignment**: set *Annotators per document* to 2. INCEpTION gives each student the next document that still needs annotators. Students cannot choose their documents. This is the simplest option for a class.
* **Static assignment**: every annotator can open every document, and the manager controls access by locking documents per user on the **Workload** page (click a cell to change its state). Use this if you want to decide exactly who does which document.

The **Workload** page (on the project dashboard) shows who is working on what, and lets you reopen a document an annotator has marked as finished by mistake.

---

## 5. Annotating

This part is for everyone.

### 5.1 Logging in and opening a document

Open the INCEpTION address you were given, log in, and click the project. On the dashboard, click **Annotation**. A dialog lists your documents: click one to open it.

The screen has three parts: the text in the middle, the action bar at the top (navigation, settings, the lock icon to finish), and the sidebar on the right, where you choose the layer and set the values of the selected annotation.

### 5.2 What the text looks like

The text comes from OCR, cleaned up. A few lines are not part of the article:

```
[p. 3]                  page 3 of the PDF starts here
[CAPTION Plate IV]      the text below is the caption of plate IV
[TABLE] ... [/TABLE]    a table, one row per line, cells separated by |
```

**Do not annotate these lines.** They are there so you can find the place in the scan. Keep the PDF open next to INCEpTION: when the text is unclear, the scan decides.

When a paragraph runs over a page break, it was joined back together, and the `[p. N]` marker comes after it. Italics and bold were removed.

### 5.3 Creating an entity

1. In the sidebar, check that the **Layer** is `Entity`.
2. Select the words with the mouse (double-click selects one word). The selection snaps to whole words.
3. In the sidebar, choose the **category**. The annotation appears in the text with its label.

To change an annotation, click it and change the value in the sidebar. To remove it, click it and press **Delete** in the sidebar. The undo and redo buttons in the action bar cancel your last actions.

Mark the whole name, with titles and initials: `Miss A. J. Cannon`, `C. H. F. Peters`, `SERGEI I. GAPOSCHKIN`. Follow the project guidelines for what to include. The point is that all annotators do the same thing.

### 5.4 Creating a relation

* **Both entities visible on screen:** click the first entity (the source), keep the mouse button down, move to the second one (the target) and release. An arrow appears. Choose its **label** in the sidebar.
* **Entities far apart:** click the source entity, scroll (or change page) to the target, **right-click** on it and choose **Link to...**. The source must stay selected in the sidebar while you look for the target.

The direction matters. For `SAME_AS`, the arrow goes **from the later mention to the earlier one**: from "he" to "Gaposchkin", not the other way around.

To cancel a relation while dragging, hold **Ctrl** when you release the mouse button.

### 5.5 Coreference

Each mention that refers to an entity already mentioned gets:

1. its own `Entity` annotation, with the same category as the entity it refers to (`he` → PERSON);
2. a `SAME_AS` arrow to the **closest earlier** mention of the same entity.

Example: "Sergei I. Gaposchkin ... **He** measured ... **Gaposchkin** later found ...". Draw `He → Sergei I. Gaposchkin` and `Gaposchkin → He`. Pointing each mention to the closest previous one keeps the arrows short. The full chain is rebuilt automatically after export.

A caption and the text can refer to the same person: link them in the same way. In the text, the mention "(Plate III)" tells you which caption to look at.

### 5.6 OCR errors

If a name in the text does not match the scan, **do not annotate around it**. Write down the document, the page (`[p. N]`), what the text says and what the scan says, in the shared error list. These errors are corrected in the source files for the next round. Annotate the word as it appears, and continue.

### 5.7 Useful settings

Under **Settings** in the action bar:

* **Page size:** how many sentences are shown at once. Increase it to see long-distance relations; decrease it if the page becomes slow.
* **Font zoom:** larger text.
* **Layer preferences:** hide a layer, or change its colors.

### 5.8 Saving and finishing

There is no save button: every change is saved immediately. If your connection drops, nothing is lost.

When you have finished a document, click the **lock icon** in the action bar to mark it as *finished*. After that you can no longer edit it, and it becomes available for curation. If you finished it by mistake, ask the TF to reopen it.

---

## 6. Curation and agreement

For the TF and curators. Both pages are on the project dashboard.

**Agreement.** Choose the feature (`Entity: category`, then `EntityRelation: label`) and a measure, then **Pairwise...**. Run it after the first few documents, not at the end. Low agreement early on usually means the guidelines are unclear, and it is still cheap to fix them and re-train. *Export... → Diagnosis* lists every position with each annotator's label, which is the quickest way to find where people disagree.

**Curation.** A document can be curated once its annotators have finished it. The curator sees the annotators' versions under their own editable version. Annotations on which the annotators agree are merged automatically. For the others, clicking an annotator's annotation copies it into the curated version.

---

## 7. Exporting the annotations

**One document:** open it on the annotation page and click **Export** in the action bar.

**The whole project:** **Settings → Export → Export backup archive**. Set the *Secondary format* to **UIMA CAS JSON**. The ZIP contains:

```
annotation/<document>/<user>.json      each annotator's annotations
curation/<document>/CURATION_USER.json the curated version
source/                                the original .txt files
```

The download is only kept for 30 minutes after the export finishes. The same archive is also a backup: it can be imported into another INCEpTION instance. Make one regularly.

Use **UIMA CAS JSON** rather than WebAnno TSV: in INCEpTION 42, TSV is a legacy format that does not support every layer configuration. To read the JSON files in Python:

```bash
pip install dkpro-cassis
python scripts/read_inception_export.py export/curation/*/CURATION_USER.json --out annotations.jsonl
```

The script lists the entities and relations of each file and writes them to a JSON Lines file: for each document, the entities (`begin`, `end`, `text`, `category`) and the relations (`source`, `target`, `label`). It expects the layer and feature names of part 2.
