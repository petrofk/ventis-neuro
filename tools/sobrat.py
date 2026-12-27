#!/usr/bin/env python3
"""Собирает dist/: ventis-neuro.zip (папка скилла) и skill.md (все в одном файле для чатов без скиллов)."""
import json, pathlib, re, zipfile
K = pathlib.Path(__file__).resolve().parent.parent
S = K / "skills/ventis-neuro"
D = K / "dist"
D.mkdir(exist_ok=True)
fajly = sorted(p for p in S.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
with zipfile.ZipFile(D / "ventis-neuro.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for p in fajly:
        i = zipfile.ZipInfo(str(pathlib.Path("ventis-neuro") / p.relative_to(S)), (2026, 1, 1, 0, 0, 0))
        i.external_attr = 0o644 << 16
        i.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(i, p.read_bytes())
ssylki = lambda s: re.sub(r"\[([^\]]+)\]\((?:references/)?[\w-]+\.md\)", r"«\1»", s)      # в одном файле относительные ссылки не работают
t = re.sub(r"\A---\n.*?\n---\n", "", (S / "SKILL.md").read_text("utf-8"), flags=re.S)
kat = json.loads((S / "assets/katalog.json").read_text("utf-8"))
o = [t.strip(), "", "> Этот файл содержит весь скилл. Справочники и скрипт приведены ниже. Можешь выполнять Python: сохрани скрипт и "
     "`katalog.json` по указанным путям. Не можешь: считай по разделу «Правила подбора».", ""]
for n in ("podbor", "normy", "tovary", "montazh", "vhodnye-dannye"):
    o += ["---", "", f"<!-- references/{n}.md -->", (S / f"references/{n}.md").read_text("utf-8").strip(), ""]
o += ["---", "", f"# Цены на {kat['data_cen']}", "", "Текущие: https://ventys.ru/yml.xml", "", "| Код | Артикул | Цена, ₽ | Карточка |", "|---|---|---|---|"]
o += [f"| {k} | {v['art'] or '—'} | {v['cena']} | {v['url']} |" for k, v in kat["tovary"].items()]
o += ["", "# scripts/podbor.py", "", "```python", (S / "scripts/podbor.py").read_text("utf-8").strip(), "```", "",
      "# assets/primer.json", "", "```json", (S / "assets/primer.json").read_text("utf-8").strip(), "```", "",
      "# assets/katalog.json", "", "```json", (S / "assets/katalog.json").read_text("utf-8").strip(), "```", ""]
(D / "skill.md").write_text(ssylki("\n".join(o)), "utf-8")
print(*(f"{p.name}: {p.stat().st_size} байт" for p in sorted(D.iterdir())), sep="\n")
