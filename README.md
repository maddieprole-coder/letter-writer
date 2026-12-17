# Letter Filler

Drop in a Word letter template, fill in the blanks on screen, and get a finished PDF
named **Name Number Letter Subject.pdf**.

## Easiest: use it in your browser (nothing to install)

Open `web/index.html`. Its online copy runs on claude.ai. Everything happens in your browser:
drop in a Word template, fill in the boxes, watch the letter update, and click **Save PDF**.
Templates you add stay saved in that browser.

The rest of this README is for the optional desktop version (`start.bat` / `start.command`),
which saves straight into folders on your computer.

## 1. Install once

You need:

- **Python 3.9 or newer**: <https://www.python.org/downloads/> (on Windows, tick *"Add Python to PATH"* during setup)
- **Microsoft Word** *or* **LibreOffice** (free: <https://www.libreoffice.org/>). This is what turns the letter into a PDF.

## 2. Start it

| Computer | Do this |
|---|---|
| Windows | Double-click **`start.bat`** |
| Mac | Double-click **`start.command`** (first time: right-click → Open) |
| Linux | Run `./start.sh` |

The first start takes a minute to set up. Your browser then opens the app at
<http://127.0.0.1:5000>. Keep the black window open while you use it.

## 3. Make a template

In any Word document, type each blank as a name inside double curly brackets:

```
{{Date}}

{{Name}}
{{Address}}

Our reference: {{Number}}

Re: {{Subject}}

Dear {{Name}},
...
```

- Use any names you like: `{{Client Name}}`, `{{Amount Owed}}`, `{{Policy Number}}`.
- A blank used several times is asked for once and filled in everywhere.
- Blanks keep the template's formatting (bold, font, size).
- Blanks work in the body, tables, headers and footers.
- `{{Date}}` (or `{{Today}}`, `{{Letter Date}}`) is pre-filled with today's date. Other dates, like `{{Contact Date}}`, are left blank.
- Names containing "address", "details", "notes", "body" or "text" get a bigger, multi-line box.

Save it as `.docx` and either drag it onto the **Drop Word templates here** box, or put it in the
`templates` folder. A sample, `templates/Example Letter.docx`, is included.

## 4. Use it

1. Click a template on the left.
2. Fill in the boxes. The bottom shows the file name it will use.
3. Click **Create PDF**. The PDF is saved in the `output` folder (click **Open output folder**).

## File name

By default the file is called:

```
{Name} {Number} {Letter} {Subject}.pdf
```

- `{Letter}` is the template's file name, e.g. `Example Letter`.
- `{Name}`, `{Number}` and `{Subject}` come from the form. If a template doesn't contain those
  blanks, the app still asks for them, just for the file name.
- So `John Smith`, `12345`, `Example Letter`, `Late payment` gives
  **`John Smith 12345 Example Letter Late payment.pdf`**.
- If that file already exists, a number is added: `... (2).pdf`. Nothing is overwritten.

## Settings (`config.json`)

| Setting | What it does |
|---|---|
| `filename_pattern` | Change the order or the fields, e.g. `"{Number} - {Name} - {Letter} - {Subject}"`. Any `{Blank Name}` works. |
| `templates_folder` | Where templates live. Can be a full path, e.g. a shared drive. |
| `output_folder` | Where PDFs are saved. Can be a full path. |
| `keep_word_copy` | `true` also saves the filled-in `.docx` next to the PDF. |
| `date_format` | Format of the pre-filled date. `%d %B %Y` gives `17 December 2026`; `%d/%m/%Y` gives `17/12/2026`. |
| `port` | Change if 5000 is already used on your computer. |

Restart isn't needed after changing settings; they're read each time.

## Troubleshooting

- **"Could not make a PDF"**: install LibreOffice, or make sure Word is installed and activated.
- **A blank isn't showing up**: check both pairs of curly brackets are there and the template is saved as `.docx` (not `.doc`).
- **Port already in use**: change `port` in `config.json`.
