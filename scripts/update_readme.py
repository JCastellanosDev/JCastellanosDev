"""Regenera las secciones automáticas del README del perfil.

Lee los repos públicos (no forks) del usuario y detecta lenguajes y
tecnologías a partir de los archivos de cada repo. Solo reescribe el
texto entre los marcadores <!-- AUTO:XXX:START --> y <!-- AUTO:XXX:END -->.
"""
import base64
import json
import os
import re
import urllib.request
from collections import Counter

USER = os.environ.get("GH_USER", "JCastellanosDev")
TOKEN = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
README = "README.md"
SKIP = {USER, "skills-introduction-to-github", "prueba"}
# Cuentan para el Stack, pero no se listan en "Actividad reciente".
HIDE_RECENT = {"Agente_Angelito"}


def api(path):
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except Exception:
        return None


# nombre -> (color, logo de simpleicons)
BADGES = {
    "Java": ("ED8B00", "openjdk"), "Python": ("3776AB", "python"),
    "JavaScript": ("F7DF1E", "javascript"), "TypeScript": ("3178C6", "typescript"),
    "HTML5": ("E34F26", "html5"), "CSS3": ("1572B6", "css3"),
    "PHP": ("777BB4", "php"), "C": ("A8B9CC", "c"), "C++": ("00599C", "cplusplus"),
    "C#": ("512BD4", "dotnet"), "Kotlin": ("7F52FF", "kotlin"), "Dart": ("0175C2", "dart"),
    "Go": ("00ADD8", "go"), "Rust": ("000000", "rust"),
    "GDScript": ("478CBF", "godotengine"), "Godot": ("478CBF", "godotengine"),
    "React": ("20232A", "react"), "React Native": ("20232A", "react"), "Expo": ("000020", "expo"), "Next.js": ("000000", "nextdotjs"),
    "Vue": ("4FC08D", "vuedotjs"), "Node.js": ("339933", "nodedotjs"),
    "Express": ("000000", "express"), "Tailwind CSS": ("06B6D4", "tailwindcss"),
    "Vite": ("646CFF", "vite"), "Flutter": ("02569B", "flutter"),
    "JavaFX": ("ED8B00", "openjdk"), "Maven": ("C71A36", "apachemaven"),
    "Gradle": ("02303A", "gradle"), "Spring": ("6DB33F", "spring"),
    "Laravel": ("FF2D20", "laravel"), "Flask": ("000000", "flask"),
    "Django": ("092E20", "django"), "FastAPI": ("009688", "fastapi"),
    "pandas": ("150458", "pandas"), "NumPy": ("013243", "numpy"),
    "SQLite": ("003B57", "sqlite"), "MySQL": ("4479A1", "mysql"),
    "PostgreSQL": ("4169E1", "postgresql"), "MongoDB": ("47A248", "mongodb"),
    "Supabase": ("3FCF8E", "supabase"), "Firebase": ("FFCA28", "firebase"),
    "Docker": ("2496ED", "docker"), "Gemini API": ("8E75B2", "googlegemini"),
    "OpenAI": ("412991", "openai"), "Git": ("F05032", "git"),
    "GitHub Actions": ("2088FF", "githubactions"), "Vercel": ("000000", "vercel"),
}

LANG_MAP = {"HTML": "HTML5", "CSS": "CSS3", "GDShader": "Godot"}

PY_LIBS = {"pandas": "pandas", "numpy": "NumPy", "flask": "Flask", "django": "Django",
           "fastapi": "FastAPI", "google.generativeai": "Gemini API", "google-generativeai": "Gemini API",
           "google-genai": "Gemini API", "from google import genai": "Gemini API",
           "openai": "OpenAI", "supabase": "Supabase"}
JS_LIBS = {"react-native": "React Native", "expo": "Expo", "react": "React", "next": "Next.js", "vue": "Vue", "express": "Express",
           "tailwindcss": "Tailwind CSS", "vite": "Vite", "@supabase/supabase-js": "Supabase",
           "firebase": "Firebase", "typescript": "TypeScript"}


def raw(repo, branch, path):
    data = api(f"/repos/{repo}/contents/{path}?ref={branch}")
    if not data or "content" not in data:
        return ""
    return base64.b64decode(data["content"]).decode("utf-8", "ignore").lower()


def detect_tech(repo):
    name, branch = repo["full_name"], repo["default_branch"]
    tree = api(f"/repos/{name}/git/trees/{branch}?recursive=1") or {}
    paths = [t["path"] for t in tree.get("tree", [])]
    files = {p.rsplit("/", 1)[-1].lower() for p in paths}
    found = set()
    if "pom.xml" in files: found.add("Maven")
    if "build.gradle" in files or "build.gradle.kts" in files: found.add("Gradle")
    if "project.godot" in files: found.add("Godot")
    if "pubspec.yaml" in files: found.add("Flutter")
    if "dockerfile" in files or "docker-compose.yml" in files: found.add("Docker")
    if "composer.json" in files and "artisan" in files: found.add("Laravel")
    if "vercel.json" in files: found.add("Vercel")
    if any(p.startswith(".github/workflows/") for p in paths): found.add("GitHub Actions")
    if any(p.endswith((".db", ".sqlite", ".sqlite3")) for p in paths): found.add("SQLite")
    if any(p.endswith(".fxml") for p in paths): found.add("JavaFX")

    text = ""
    for p in paths:
        base = p.rsplit("/", 1)[-1].lower()
        if base in ("requirements.txt", "pyproject.toml", "package.json", "pom.xml") and p.count("/") <= 2 and "node_modules" not in p:
            text += raw(name, branch, p)
    for p in [p for p in paths if p.endswith((".py", ".java", ".php"))][:15]:
        text += raw(name, branch, p)
    for lib, tech in PY_LIBS.items():
        if re.search(rf"(^|[^\w.]){re.escape(lib)}\b", text): found.add(tech)
    if "import sqlite3" in text or "jdbc:sqlite" in text: found.add("SQLite")
    if "jdbc:mysql" in text or "mysqli" in text or "pymysql" in text: found.add("MySQL")
    if "psycopg" in text or "jdbc:postgresql" in text: found.add("PostgreSQL")
    if "import javafx" in text: found.add("JavaFX")
    if "spring-boot" in text: found.add("Spring")
    for lib, tech in JS_LIBS.items():
        if f'"{lib}"' in text: found.add(tech)
    if '"dependencies"' in text: found.add("Node.js")
    return found


# Descripciones propias para colaboraciones (repo -> (nombre, descripción, tecnologías))
COLLAB_INFO = {
    "Pholis07/iMoney": ("iMoney", "Administrador de finanzas personales con lectura de tickets e IA. Proyecto Integrador UTCH y Concurso Emprendedor 2026", "React Native, Expo, Node.js, Express, Firestore, Gemini"),
    "MmiguelDev/safeCuu": ("SafeCUU", "App móvil de seguridad para Chihuahua con mapa y ubicación", "React Native, Expo, TypeScript"),
    "MmiguelDev/parktap": ("ParkTap", "Estacionamiento inteligente con NFC: el celular marca el cajón ocupado en tiempo real. Hackathon Espacios Inteligentes UTCH", "TypeScript, NFC, Android"),
}

COLLAB_FALLBACK = {
    "Pholis07/iMoney": {"homepage": "https://imoney-demo.vercel.app", "commits": 7},
}


def collab_repos():
    """Repos de otros donde tengo al menos un commit."""
    out = []
    for r in api("/user/repos?per_page=100&affiliation=collaborator,organization_member") or []:
        if r["owner"]["login"] == USER or r["fork"]:
            continue
        commits = api(f"/repos/{r['full_name']}/commits?author={USER}&per_page=100") or []
        if commits:
            r["_my_commits"] = len(commits)
            out.append(r)
    # Repos que el token no puede leer (privados de otros): se muestran con datos fijos.
    seen = {r["full_name"] for r in out}
    for full, fb in COLLAB_FALLBACK.items():
        if full not in seen:
            out.append({"full_name": full, "name": full.split("/")[1], "private": True,
                        "homepage": fb["homepage"], "_my_commits": fb["commits"],
                        "description": None, "language": None, "_static": True})
    return sorted(out, key=lambda r: -r["_my_commits"])


def safe(s):
    """Texto de repos ajenos: sin saltos de línea ni sintaxis markdown/HTML."""
    s = re.sub(r"\s+", " ", str(s or "—")).strip()[:160]
    return re.sub(r"([\\`*_\[\]()<>!|#])", r"\\\1", s)


def safe_url(u):
    return u if isinstance(u, str) and re.fullmatch(r"https://[\w.-]+(/[\w./~%-]*)?", u) else None


def badge(name):
    color, logo = BADGES.get(name, ("555555", ""))
    label = name.replace("-", "--").replace(" ", "%20").replace("#", "%23").replace("+", "%2B")
    return f"![{name}](https://img.shields.io/badge/{label}-{color}?style=for-the-badge&logo={logo}&logoColor=white)"


def bar(pct, width=20):
    n = round(pct / 100 * width)
    return "█" * n + "░" * (width - n)


def replace(text, key, body):
    pat = re.compile(rf"(<!-- AUTO:{key}:START -->).*?(<!-- AUTO:{key}:END -->)", re.S)
    return pat.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(2)}", text)


def main():
    # Con PROFILE_TOKEN (PAT) se incluyen también los repos privados.
    if os.environ.get("PROFILE_TOKEN"):
        src = api("/user/repos?per_page=100&affiliation=owner&visibility=all&sort=pushed")
    else:
        src = api(f"/users/{USER}/repos?per_page=100&type=owner&sort=pushed")
    repos = [r for r in (src or [])
             if not r["fork"] and not r["archived"] and r["name"] not in SKIP
             and r["owner"]["login"] == USER]
    if not repos:
        raise SystemExit("No se pudieron leer los repos; README sin cambios.")

    lang_bytes, tech = Counter(), {"Git"}
    for r in repos:
        for lang, b in (api(f"/repos/{USER}/{r['name']}/languages") or {}).items():
            lang_bytes[lang] += b
        tech |= detect_tech(r)

    collabs = collab_repos()
    for r in collabs:
        if not r.get("_static"):
            tech |= detect_tech(r)

    total = sum(lang_bytes.values()) or 1
    rows = ["| Lenguaje | Uso | % |", "|---|---|---:|"]
    for lang, b in lang_bytes.most_common(8):
        pct = b * 100 / total
        if pct < 0.5:
            continue
        rows.append(f"| {lang} | `{bar(pct)}` | {pct:.1f}% |")

    langs = list(dict.fromkeys(LANG_MAP.get(l, l) for l, _ in lang_bytes.most_common()))
    langs_badges = " ".join(badge(l) for l in langs if l in BADGES)
    tech_badges = " ".join(badge(t) for t in sorted(tech) if t not in langs)

    recent = ["| Proyecto | Descripción | Lenguaje |", "|---|---|---|"]
    for r in [r for r in repos if not r["private"] and r["name"] not in HIDE_RECENT][:6]:
        desc = safe(r["description"])
        recent.append(f"| [{r['name']}]({r['html_url']}) | {desc} | {r['language'] or '—'} |")

    collab = ["| Proyecto | Qué hace | Tecnologías | Mis commits |", "|---|---|---|---:|"]
    for r in collabs:
        name, desc, techs = COLLAB_INFO.get(r["full_name"], (r["name"], r["description"] or "—", r["language"] or "—"))
        name, desc, techs = safe(name), safe(desc), safe(techs)
        home = safe_url(r.get("homepage"))
        if not r["private"]:
            link = f"[{name}](https://github.com/{r['full_name']})"
        elif home:
            link = f"[{name}]({home}) (demo)"
        else:
            link = name
        collab.append(f"| {link} | {desc} | {techs} | {int(r['_my_commits'])} |")

    with open(README, encoding="utf-8") as f:
        text = f.read()
    text = replace(text, "LANGS", "\n".join(rows))
    text = replace(text, "STACK", f"**Lenguajes**\n\n{langs_badges}\n\n**Frameworks, librerías y herramientas**\n\n{tech_badges}")
    text = replace(text, "RECENT", "\n".join(recent))
    if collabs:
        text = replace(text, "COLLAB", "\n".join(collab))
    with open(README, "w", encoding="utf-8") as f:
        f.write(text)


if __name__ == "__main__":
    main()
