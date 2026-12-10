"""Build the assignment report (.docx) on the title page template.

Usage:  python3 build_report.py
Looks for each screenshot in ./screenshots/ first, then ./sample-screenshots/.
Missing screenshots are skipped and listed at the end. Needs no extra packages.
"""

import os
import re
import struct
import zipfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "FA23-BSE-077-template.docx")
OUT = os.path.join(HERE, "FA23-BSE-077(Jenkins Assignment).docx")
FOLDERS = [os.path.join(HERE, "screenshots"), os.path.join(HERE, "sample-screenshots")]

SUBJECT = "Cloud Computing"
ASSIGNMENT = "Jenkins CI/CD Pipeline"
DAY, MONTH = "9", "December"

# (heading or None, [(candidate file names, one line of text), ...])
SECTIONS = [
    ("1. Selected Application", [
        (["01-website.png", "website.png"], "Study Board is a task list built with Flask and PostgreSQL."),
    ]),
    ("2. GitHub Repository", [
        (["02-github-repo.png"], "All project files are pushed to the GitHub repository."),
    ]),
    ("3. Jenkins Setup", [
        (["03-plugins.png"], "The Docker Pipeline, GitHub and Email Extension plugins are installed."),
        (["04-email-settings.png"], "Jenkins sends email through the SMTP server on port 1025."),
        (["05-job-config.png"], "The pipeline job reads the Jenkinsfile from GitHub."),
        (["06-webhook.png"], "The GitHub webhook points to the Jenkins server."),
    ]),
    ("4. Pipeline Run", [
        (["07-stage-view.png"], "All five stages of the pipeline passed."),
        (["08-lint.png"], "Stage 1 checks the code with Ruff and finds no problems."),
        (["09-build.png"], "Stage 2 installs the dependencies and checks that the app builds."),
        (["10-deploy.png"], "Stage 3 starts the web and database containers and both are healthy."),
        (["11-selenium.png"], "Stage 4 runs the 5 Selenium tests from their own Docker image."),
    ]),
    ("5. Test Report and Artifacts", [
        (["12-test-results.png"], "Jenkins shows the 5 passed tests from report.xml."),
        (["13-artifacts.png"], "report.xml and the lint report are saved as build artifacts."),
    ]),
    ("6. Deployed Application and Database", [
        (["14-deployed.png"], "The deployed app is available on port 8083."),
        (["15-database.png"], "Tasks added on the website are stored in the database container."),
    ]),
    ("7. Email Notification", [
        (["16-email-success.png", "mailpit-success-email.png"], "The email has the build number, status, URL and report.xml."),
        (["17-email-inbox.png", "mailpit-inbox.png"], "Emails arrive for both successful and failed builds."),
        (["18-failed-run.png"], "A lint error stops the pipeline at Stage 1."),
    ]),
]

CODE_FILES = [
    ("Jenkinsfile", "Jenkinsfile"),
    ("Dockerfile (web application)", "Dockerfile"),
    ("Dockerfile (Selenium tests)", "tests/Dockerfile"),
    ("docker-compose.yml", "docker-compose.yml"),
    ("Selenium test cases", "tests/test_taskboard.py"),
    ("Selenium setup", "tests/conftest.py"),
]

TNR = '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman" w:eastAsia="Times New Roman"/>'
CON = '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="Courier New" w:eastAsia="Courier New"/>'

body, media = [], []   # media: (rId, name, bytes)
missing = []


def heading(text, level=1):
    size, before = (32, 240) if level == 1 else (26, 200)
    body.append(
        f'<w:p><w:pPr><w:pStyle w:val="Heading{level}"/><w:keepNext/><w:spacing w:before="{before}" w:after="100"/></w:pPr>'
        f'<w:r><w:rPr>{TNR}<w:b/><w:color w:val="000000"/><w:sz w:val="{size}"/></w:rPr><w:t>{escape(text)}</w:t></w:r></w:p>')


def line(text):
    body.append(f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="60" w:after="80"/></w:pPr>'
                f'<w:r><w:rPr>{TNR}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>')


def png_size(data):
    return struct.unpack(">II", data[16:24])


def picture(path):
    data = open(path, "rb").read()
    w, h = png_size(data)
    idx = len(media) + 1
    rid, name = f"rIdShot{idx}", f"shot{idx}.png"
    media.append((rid, name, data))
    cx = 5669280                      # 6.2 in, fits the A4 text width
    cy = int(cx * h / w)
    max_cy = 6400800                  # 7 in
    if cy > max_cy:
        cx, cy = int(cx * max_cy / cy), max_cy
    pid = 3000 + idx
    body.append(
        f'<w:p><w:pPr><w:spacing w:before="0" w:after="200"/><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:noProof/></w:rPr><w:drawing>'
        f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{pid}" name="Picture {pid}"/>'
        f'<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        f'<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="{pid}" name="{name}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
        f'</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')


def code(text):
    lines = text.rstrip("\n").split("\n")
    for i, ln in enumerate(lines):
        after = "160" if i == len(lines) - 1 else "0"
        body.append(f'<w:p><w:pPr><w:shd w:val="clear" w:color="auto" w:fill="121314"/><w:spacing w:after="{after}" w:line="260" w:lineRule="atLeast"/><w:rPr>{CON}<w:sz w:val="17"/></w:rPr></w:pPr>'
                    f'<w:r><w:rPr>{CON}<w:color w:val="D4D4D4"/><w:sz w:val="17"/></w:rPr><w:t xml:space="preserve">{escape(ln) if ln else " "}</w:t></w:r></w:p>')


def find(candidates):
    for folder in FOLDERS:
        for name in candidates:
            p = os.path.join(folder, name)
            if os.path.exists(p):
                return p
    return None


for title, items in SECTIONS:
    found = [(find(c), c[0], t) for c, t in items]
    for p, name, _ in found:
        if p is None:
            missing.append(name)
    found = [f for f in found if f[0]]
    if not found:
        continue
    heading(title)
    for p, _, text in found:
        line(text)
        picture(p)

heading("8. Source Code")
for label, rel in CODE_FILES:
    heading(label, 2)
    code(open(os.path.join(HERE, rel)).read())

# ---------------------------------------------------------------- assemble from the template
zin = zipfile.ZipFile(TEMPLATE)
files = {n: zin.read(n) for n in zin.namelist()}
doc = files["word/document.xml"].decode()
start = doc.index("<w:body>") + len("<w:body>")
head, rest = doc[:start], doc[start:]
title_part = rest[: rest.rindex("</w:tbl>") + len("</w:tbl>")]
sect = re.search(r"<w:sectPr.*?</w:sectPr>", rest, re.S).group(0)

VAL = '<w:rPr><w:rFonts w:eastAsia="Aptos" w:cs="Times New Roman" w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:kern w:val="2"/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr>'
EMPTY = "<w:r><w:rPr></w:rPr></w:r>"


def fill_after(label, value, s):
    i = s.index(f"<w:t>{label}</w:t>")
    j = s.index(EMPTY, i)
    return s[:j] + f'<w:r>{VAL}<w:t xml:space="preserve">{escape(value)}</w:t></w:r>' + s[j + len(EMPTY):]


title_part = fill_after("Subject:", SUBJECT, title_part)
title_part = fill_after("Assignment:", ASSIGNMENT, title_part)
title_part = title_part.replace("<w:t>22</w:t>", f"<w:t>{DAY}</w:t>", 1)
title_part = title_part.replace("> September<", f"> {MONTH}<", 1)

# page numbers only: footer on pages 2+, none on the title page
sect = sect.replace('w:footer="0"', 'w:footer="567"')
sect = sect.replace('<w:type w:val="nextPage"/>',
                    '<w:footerReference w:type="default" r:id="rIdFooter1"/><w:footerReference w:type="first" r:id="rIdFooter2"/><w:type w:val="nextPage"/>')
sect = sect.replace("<w:textDirection", "<w:titlePg/><w:textDirection", 1)

page_break = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
files["word/document.xml"] = (head + title_part + page_break + "".join(body) + sect + "</w:body></w:document>").encode()

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
files["word/footer1.xml"] = (
    f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
    f'<w:r><w:rPr>{TNR}</w:rPr><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:rPr>{TNR}</w:rPr><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
    f'<w:r><w:rPr>{TNR}</w:rPr><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:rPr>{TNR}</w:rPr><w:t>2</w:t></w:r>'
    f'<w:r><w:rPr>{TNR}</w:rPr><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>').encode()
files["word/footer2.xml"] = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {NS}><w:p/></w:ftr>'.encode()

rels = files["word/_rels/document.xml.rels"].decode()
add = "".join(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{n}"/>' for rid, n, _ in media)
add += '<Relationship Id="rIdFooter1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
add += '<Relationship Id="rIdFooter2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer2.xml"/>'
files["word/_rels/document.xml.rels"] = rels.replace("</Relationships>", add + "</Relationships>").encode()

ctypes = files["[Content_Types].xml"].decode()
ftr = "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"
files["[Content_Types].xml"] = ctypes.replace(
    "</Types>", f'<Override PartName="/word/footer1.xml" ContentType="{ftr}"/><Override PartName="/word/footer2.xml" ContentType="{ftr}"/></Types>').encode()

for _, n, data in media:
    files[f"word/media/{n}"] = data

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", files.pop("[Content_Types].xml"))
    for n, data in files.items():
        z.writestr(n, data)

print(f"Built {os.path.basename(OUT)} with {len(media)} screenshots.")
if missing:
    print("Still missing (put these in ./screenshots/):")
    for m in missing:
        print("  ", m)
