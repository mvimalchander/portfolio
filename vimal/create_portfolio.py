from __future__ import annotations

import argparse
import re
import shutil
from dataclasses import asdict, dataclass, is_dataclass
from datetime import date
from html import escape
from pathlib import Path



DEFAULT_CV = Path(r"C:\Users\vimal\Downloads\VIMAL CHANDER.pdf")
DEFAULT_COVER_LETTER = Path(r"C:\Users\vimal\Downloads\Vimal Chander Cover Letter.pdf")
DEFAULT_HERO = Path("assets/vimal-chander-profile.jpg")
DEFAULT_OUTPUT = Path("portfolio")


@dataclass(frozen=True)
class AssetPaths:
    hero: str
    cv: str
    cover_letter: str


def extract_pdf_text(path: Path) -> str:
    try:
        from PyPDF2 import PdfReader
    except ModuleNotFoundError:
        return (
            "PDF text extraction skipped because PyPDF2 is not installed. "
            f"The portfolio still uses the curated content already structured from this source.\nSource file: {path}"
        )

    reader = PdfReader(str(path))
    pages: list[str] = []
    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        pages.append(f"--- Page {page_number} ---\n{page_text.strip()}")
    return "\n\n".join(pages)


def normalize_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def copy_asset(source: Path, destination: Path) -> None:
    if not source.exists():
        raise FileNotFoundError(f"Missing asset: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


class TemplateValue(dict):
    def __getattr__(self, key: str):
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc


def to_template_value(value):
    if is_dataclass(value) and not isinstance(value, type):
        value = asdict(value)
    if isinstance(value, dict):
        return TemplateValue({key: to_template_value(item) for key, item in value.items()})
    if isinstance(value, list):
        return [to_template_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(to_template_value(item) for item in value)
    return value


def render_template(template: str, **context) -> str:
    tokens = re.split(r"({{.*?}}|{%.*?%})", template, flags=re.DOTALL)
    prepared = {key: to_template_value(value) for key, value in context.items()}
    rendered, position = render_tokens(tokens, 0, prepared)
    if position != len(tokens):
        raise ValueError("Template ended before all tokens were rendered.")
    return rendered


def render_tokens(tokens: list[str], position: int, context: dict) -> tuple[str, int]:
    output: list[str] = []
    while position < len(tokens):
        token = tokens[position]
        if token.startswith("{{") and token.endswith("}}"):
            value = eval_template_expr(token[2:-2].strip(), context)
            output.append(escape(str(value), quote=True))
            position += 1
            continue
        if token.startswith("{%") and token.endswith("%}"):
            statement = token[2:-2].strip()
            if statement in {"endfor", "else", "endif"}:
                return "".join(output), position
            if statement.startswith("for "):
                output.append(render_for_block(tokens, position, statement, context))
                position = find_matching_tag(tokens, position, "for", "endfor") + 1
                continue
            if statement.startswith("if "):
                output.append(render_if_block(tokens, position, statement, context))
                position = find_if_parts(tokens, position)[1] + 1
                continue
            raise ValueError(f"Unsupported template statement: {statement}")
        output.append(token)
        position += 1
    return "".join(output), position


def render_for_block(tokens: list[str], position: int, statement: str, context: dict) -> str:
    match = re.fullmatch(r"for\s+([A-Za-z_][A-Za-z0-9_]*)\s+in\s+(.+)", statement)
    if not match:
        raise ValueError(f"Invalid for statement: {statement}")
    variable_name, expression = match.groups()
    items = eval_template_expr(expression, context)
    end_position = find_matching_tag(tokens, position, "for", "endfor")
    block_tokens = tokens[position + 1 : end_position]
    rendered: list[str] = []
    for index, item in enumerate(items, start=1):
        child_context = dict(context)
        child_context[variable_name] = to_template_value(item)
        child_context["loop"] = TemplateValue({"index": index})
        block_html, block_position = render_tokens(block_tokens, 0, child_context)
        if block_position != len(block_tokens):
            raise ValueError("Nested for block did not render completely.")
        rendered.append(block_html)
    return "".join(rendered)


def render_if_block(tokens: list[str], position: int, statement: str, context: dict) -> str:
    else_position, endif_position = find_if_parts(tokens, position)
    condition = bool(eval_template_expr(statement[3:].strip(), context))
    if condition:
        block_tokens = tokens[position + 1 : else_position or endif_position]
    elif else_position is not None:
        block_tokens = tokens[else_position + 1 : endif_position]
    else:
        return ""
    rendered, block_position = render_tokens(block_tokens, 0, context)
    if block_position != len(block_tokens):
        raise ValueError("Nested if block did not render completely.")
    return rendered


def find_matching_tag(tokens: list[str], position: int, opener: str, closer: str) -> int:
    depth = 0
    for index in range(position + 1, len(tokens)):
        statement = template_statement(tokens[index])
        if not statement:
            continue
        if statement.startswith(f"{opener} "):
            depth += 1
        elif statement == closer:
            if depth == 0:
                return index
            depth -= 1
    raise ValueError(f"Missing {closer} for {opener} block.")


def find_if_parts(tokens: list[str], position: int) -> tuple[int | None, int]:
    depth = 0
    else_position: int | None = None
    for index in range(position + 1, len(tokens)):
        statement = template_statement(tokens[index])
        if not statement:
            continue
        if statement.startswith("if "):
            depth += 1
        elif statement == "endif":
            if depth == 0:
                return else_position, index
            depth -= 1
        elif statement == "else" and depth == 0:
            else_position = index
    raise ValueError("Missing endif for if block.")


def template_statement(token: str) -> str:
    if token.startswith("{%") and token.endswith("%}"):
        return token[2:-2].strip()
    return ""


def eval_template_expr(expression: str, context: dict):
    return eval(expression, {"__builtins__": {}}, context)


def portfolio_data(source_cv: str, source_cover: str) -> dict:
    return {
        "name": "Vimal Chander",
        "role": "Biomedical Engineer",
        "kicker": "Gait analysis | Functional anthropometry | Computational neuroscience",
        "summary": (
            "Biomedical engineering researcher with experience across gait analysis, "
            "functional anthropometric measurement, computational neuroscience, "
            "machine learning, computer vision, 3D human modelling, and simulation. "
            "Currently pursuing a PhD in Biomedical Engineering at IIT Madras, with "
            "prior research experience as a Senior Research Fellow at Christian "
            "Medical College and Hospital."
        ),
        "cover_positioning": (
            "Interested in research and engineering roles spanning clinical "
            "biomechanics, human factors engineering, rehabilitation technology, "
            "assistive systems, product development, and human movement modelling."
        ),
        "about_me": [
            (
                "I am Vimal Chander, a Biomedical Engineer and PhD research scholar at IIT Madras, "
                "specializing in biomechanics, gait analysis, functional anthropometry, computational "
                "neuroscience, computer vision, and human movement modelling. My work focuses on "
                "developing advanced measurement, simulation, and analysis systems to understand human "
                "movement, functional ability, rehabilitation, muscle performance, and human-centered design."
            ),
            (
                "With professional research experience as a Senior Research Fellow at Christian Medical "
                "College and Hospital, India, and academic experience at NIT Trichy, I have worked on "
                "multidisciplinary projects involving biomedical engineering, motion capture, functional "
                "electrical stimulation, inverse dynamics, surface EMG analysis, 3D human modelling, and "
                "computational simulation. My research experience includes nationally funded projects from "
                "DBT, DRDO, and ISRO-HSFC, allowing me to contribute to healthcare, defense, rehabilitation, "
                "and space biomechanics applications."
            ),
            (
                "My current research interests include the study of muscle atrophy, muscle activation, and "
                "human movement adaptation under different gravitational conditions such as normal gravity, "
                "simulated microgravity, and altered loading environments. I am particularly interested in "
                "understanding how reduced or modified gravitational loading affects muscle strength, gait, "
                "posture, balance, and neuromuscular control. This research direction supports the development "
                "of exercise protocols, rehabilitation strategies, and biomechanical assessment tools for both "
                "clinical and spaceflight-related applications."
            ),
            (
                "I am also working on the development of advanced force measurement systems, including force "
                "plate technologies based on light-based sensing principles such as Total Internal Reflection "
                "and Frustrated Total Internal Reflection. This approach aims to measure ground reaction forces, "
                "pressure distribution, and foot-surface interaction using optical methods. Such systems can "
                "support gait analysis, balance assessment, rehabilitation monitoring, sports performance "
                "evaluation, and inverse dynamics-based biomechanical modelling."
            ),
            (
                "Another important area of my work is understanding the role of the motor cortex and premotor "
                "cortex in human locomotion using Visual-Kinesthetic Coupling. By integrating virtual reality, "
                "visual perturbations, treadmill-based movement, gait parameters, and psychophysical analysis, "
                "my research explores how visual information and body-based sensory feedback influence walking "
                "adaptation. This helps in identifying whether visual cues dominate kinesthetic feedback during "
                "movement and provides insights into sensorimotor control, gait perception, and neuro-biomechanical "
                "coordination."
            ),
            (
                "My technical expertise includes computational biomechanics, machine learning, computer vision, "
                "3D modelling, biomechanical simulation, and software development using Python, C#, MATLAB, "
                "Unity XR, COMSOL Multiphysics, Simpleware, ANSYS, 3D Slicer, HTC Vive, IMU-based systems, and "
                "motion capture platforms. I am particularly focused on integrating anthropometric data, range "
                "of motion, strength measurements, kinematics, kinetics, EMG, pressure distribution, and "
                "computational models to create accurate and practical tools for human movement analysis."
            ),
            (
                "My professional goal is to contribute to innovative research and product development in biomedical "
                "engineering, clinical biomechanics, human factors engineering, assistive technology, rehabilitation "
                "systems, sports biomechanics, defense biomechanics, and space biomechanics. I aim to bridge "
                "engineering, healthcare, neuroscience, and human performance through reliable measurement systems, "
                "intelligent analysis tools, and practical solutions that improve quality of life, movement efficiency, "
                "and functional performance."
            ),
        ],
        "contact": [
            {"label": "Email", "value": "mvimalchander@gmail.com", "href": "mailto:mvimalchander@gmail.com"},
            {"label": "IIT Madras", "value": "am22d008@smail.iitm.ac.in", "href": "mailto:am22d008@smail.iitm.ac.in"},
            {"label": "Phone", "value": "+91-9944669133", "href": "tel:+919944669133"},
            {"label": "Location", "value": "Vellore, India", "href": ""},
        ],
        "stats": [
            {"value": "4.9 years", "label": "Senior Research Fellow at CMC"},
            {"value": "4+ years", "label": "Research scholar experience at IIT Madras"},
            {"value": "3", "label": "Nationally funded research projects"},
            {"value": "2027", "label": "Expected PhD completion"},
        ],
        "focus_areas": [
            {
                "title": "Computational biomechanics",
                "body": "Gait analysis, inverse dynamics, kinematics, kinetics, and human movement performance assessment.",
            },
            {
                "title": "Functional anthropometry",
                "body": "Measurement and prediction of human dimensions for workplace, tool, posture, reach, and clearance design.",
            },
            {
                "title": "Computational neuroscience",
                "body": "Simulation-driven study of functional electrical stimulation and current flow in tissue models.",
            },
            {
                "title": "Computer vision and machine learning",
                "body": "Data-driven modelling workflows that support motion analysis, prediction, and measurement systems.",
            },
            {
                "title": "3D human modelling",
                "body": "Human modelling and simulation pipelines using COMSOL, Simpleware, ANSYS, 3D Slicer, Unity, and XR tools.",
            },
            {
                "title": "Rehabilitation technology",
                "body": "Interdisciplinary systems for assistive, clinical, and human-centered engineering applications.",
            },
            {
                "title": "Muscle atrophy",
                "body": "Study of muscle activation, strength loss, adaptation, and rehabilitation strategies under normal gravity, simulated microgravity, and altered loading environments.",
            },
            {
                "title": "Force plate on light-based sensing principles",
                "body": "Development of optical force plate systems using Total Internal Reflection and Frustrated Total Internal Reflection for ground reaction force, pressure distribution, and foot-surface interaction analysis.",
            },
        ],
        "projects": [
            {
                "funding": "Department of Biotechnology (DBT), India",
                "title": "Stimulus Router System using functional electrical stimulation",
                "body": (
                    "Studied feasibility of a stimulus router system for deeply innervated nerve and muscle targets in "
                    "spinal cord injury and stroke rehabilitation contexts. Built computational neuroscience models "
                    "from MRI-derived human models to analyze current flow through tissue and compare simulated "
                    "behavior with theoretical understanding."
                ),
                "tools": ["COMSOL Multiphysics", "Simpleware", "Python", "NEURON", "Octave/MATLAB", "ANSYS"],
            },
            {
                "funding": "DRDO, India",
                "title": "Motion Capture System for Upper and Lower Limb",
                "body": (
                    "Calculated upper and lower limb kinematics and kinetics from 3D marker data, force-plate data, "
                    "and surface EMG. Supported active and passive marker workflows, inverse dynamics analysis, "
                    "and motion visualization for gait cycles and lifting tasks."
                ),
                "tools": ["Visual Studio", ".NET C#", "PhaseSpace", "MotionBuilder", "Unity", "DirectX 12"],
            },
            {
                "funding": "ISRO-HSFC, India",
                "title": "Functional Anthropometric Measurement",
                "body": (
                    "Developed methods for measuring and predicting anthropometric parameters that affect human-centered "
                    "design. Integrated static dimensions, range of motion, strength measurements, and biomechanical "
                    "modelling to improve workplace, tool, posture, support, vision, and comfort analysis."
                ),
                "tools": ["Unity", "Python", "HTC Vive", "IMU systems", "Biomechanical modelling"],
            },
        ],
        "experience": [
            {
                "role": "PhD Research Scholar, Biomedical Engineering",
                "org": "IIT Madras, India",
                "date": "Current - expected completion June 2027",
                "body": "Research focus spanning biomedical engineering, biomechanics, human movement modelling, and anthropometric systems.",
            },
            {
                "role": "Senior Research Fellow",
                "org": "Christian Medical College and Hospital, India",
                "date": "Oct 2017 - July 2022",
                "body": "Led and contributed to funded biomedical engineering research across stimulation modelling, gait analysis, and measurement systems.",
            },
            {
                "role": "Faculty",
                "org": "NIT Trichy, India",
                "date": "Aug 2016 - July 2017",
                "body": "Academic teaching and technical guidance in engineering contexts.",
            },
        ],
        "education": [
            {"degree": "PhD, Biomedical Engineering", "institution": "IIT Madras, India", "date": "Expected June 2027"},
            {"degree": "MTech, Information Technology", "institution": "Anna University, India", "date": "June 2014"},
            {"degree": "BTech, Information Technology", "institution": "Anna University, India", "date": "June 2010"},
        ],
        "skill_groups": [
            {
                "title": "Core domains",
                "items": [
                    "Computational biomechanics",
                    "Gait analysis",
                    "Functional anthropometry",
                    "Human movement modelling",
                    "Clinical biomechanics",
                    "Human factors engineering",
                ],
            },
            {
                "title": "Programming and systems",
                "items": ["Python", "C#", "MATLAB", "Octave", "Unity", "XR", ".NET", "DirectX 12"],
            },
            {
                "title": "Simulation and modelling",
                "items": ["COMSOL Multiphysics", "Simpleware", "ANSYS", "3D Slicer", "NEURON", "3D human modelling"],
            },
            {
                "title": "Measurement platforms",
                "items": ["Motion capture", "Force plates", "Surface EMG", "HTC Vive", "IMU systems", "PhaseSpace"],
            },
        ],
        "certifications": ["Machine Learning, Stanford Online"],
        "source_lengths": {
            "cv": len(source_cv),
            "cover_letter": len(source_cover),
        },
    }


HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ data.name }} | {{ data.role }} Portfolio</title>
  <meta name="description" content="{{ data.summary }}">
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <header class="site-header">
    <a class="brand" href="#top" aria-label="{{ data.name }} home">
      <span class="brand-mark">VC</span>
      <span>{{ data.name }}</span>
    </a>
    <nav aria-label="Portfolio navigation">
      <a href="#about">About</a>
      <a href="#focus">Focus</a>
      <a href="#projects">Projects</a>
      <a href="#experience">Experience</a>
      <a href="#contact">Contact</a>
    </nav>
    <a class="nav-action" href="{{ assets.cv }}" download>Download CV</a>
  </header>

  <main id="top">
    <section class="hero">
      <div class="hero-copy-block">
        <p class="eyebrow">{{ data.role }}</p>
        <h1>Hello, I'm <span>{{ data.name }}</span></h1>
        <p class="kicker">{{ data.kicker }}</p>
        <p class="hero-copy">{{ data.summary }}</p>
        <div class="hero-actions" aria-label="Primary actions">
          <a class="button button-primary" href="mailto:{{ data.contact[0].value }}">Contact Me</a>
          <a class="button button-secondary" href="{{ assets.cover_letter }}" download>Cover Letter</a>
        </div>
      </div>

      <div class="hero-visual" aria-label="Biomedical engineering portfolio visual">
        <div class="portrait-panel">
          <img src="{{ assets.hero }}" alt="Portrait of Vimal Chander">
          <div class="availability-badge">
            <span></span>
            Research and Engineering
          </div>
        </div>
        <div class="floating-card floating-card-top">
          <strong>Biomechanics</strong>
          <span>Gait, kinetics, EMG, motion capture</span>
        </div>
        <div class="floating-card floating-card-bottom">
          <strong>3 funded projects</strong>
          <span>DBT, DRDO, ISRO-HSFC</span>
        </div>
      </div>
    </section>

    <section id="about" class="section about-section">
      <div class="section-inner about-layout">
        <div class="section-heading about-heading">
          <p class="eyebrow">About Me</p>
          <h2>Biomedical engineering research across movement, muscle performance, rehabilitation, and space biomechanics.</h2>
        </div>
        <article class="about-card">
          {% for paragraph in data.about_me %}
          <p>{{ paragraph }}</p>
          {% endfor %}
        </article>
      </div>
    </section>

    <section class="stats-band" aria-labelledby="portfolio-snapshot">
      <div class="section-inner stats-layout">
        <div class="section-heading compact-heading">
          <p class="eyebrow">Portfolio snapshot</p>
          <h2 id="portfolio-snapshot">Human movement research, simulation, and measurement systems.</h2>
        </div>
        <div class="stats-grid">
          {% for stat in data.stats %}
          <article class="stat-tile">
            <strong>{{ stat.value }}</strong>
            <span>{{ stat.label }}</span>
          </article>
          {% endfor %}
        </div>
      </div>
    </section>

    <section id="focus" class="section focus-section">
      <div class="section-inner">
        <div class="section-heading center-heading">
          <p class="eyebrow">Research focus</p>
          <h2>Applied biomedical engineering expertise</h2>
        </div>
        <div class="focus-grid">
          {% for item in data.focus_areas %}
          <article class="focus-card">
            <span class="card-number">0{{ loop.index }}</span>
            <h3>{{ item.title }}</h3>
            <p>{{ item.body }}</p>
          </article>
          {% endfor %}
        </div>
      </div>
    </section>

    <section id="projects" class="section projects-section">
      <div class="section-inner">
        <div class="section-heading split-heading">
          <div>
            <p class="eyebrow">Selected funded projects</p>
            <h2>Work across DBT, DRDO, and ISRO-HSFC research programs</h2>
          </div>
          <p>{{ data.cover_positioning }}</p>
        </div>
        <div class="project-list">
          {% for project in data.projects %}
          <article class="project-card">
            <div class="project-index">0{{ loop.index }}</div>
            <div class="project-body">
              <p class="project-funding">{{ project.funding }}</p>
              <h3>{{ project.title }}</h3>
              <p>{{ project.body }}</p>
            </div>
            <ul class="tool-list" aria-label="Project tools">
              {% for tool in project.tools %}
              <li>{{ tool }}</li>
              {% endfor %}
            </ul>
          </article>
          {% endfor %}
        </div>
      </div>
    </section>

    <section id="experience" class="section experience-section">
      <div class="section-inner two-column">
        <div>
          <div class="section-heading">
            <p class="eyebrow">Experience</p>
            <h2>Research and academic background</h2>
          </div>
          <div class="timeline">
            {% for item in data.experience %}
            <article class="timeline-item">
              <span>{{ item.date }}</span>
              <h3>{{ item.role }}</h3>
              <p class="org">{{ item.org }}</p>
              <p>{{ item.body }}</p>
            </article>
            {% endfor %}
          </div>
        </div>
        <aside class="side-panel" aria-labelledby="education-heading">
          <p class="eyebrow">Education</p>
          <h2 id="education-heading">Academic path</h2>
          <div class="education-list">
            {% for item in data.education %}
            <article>
              <h3>{{ item.degree }}</h3>
              <p>{{ item.institution }}</p>
              <span>{{ item.date }}</span>
            </article>
            {% endfor %}
          </div>
          <div class="certification">
            <h3>Certification</h3>
            {% for item in data.certifications %}
            <p>{{ item }}</p>
            {% endfor %}
          </div>
        </aside>
      </div>
    </section>

    <section class="section toolkit-section">
      <div class="section-inner">
        <div class="section-heading center-heading">
          <p class="eyebrow">Technical toolkit</p>
          <h2>Tools and methods used across modelling, analysis, and measurement</h2>
        </div>
        <div class="skill-groups">
          {% for group in data.skill_groups %}
          <article class="skill-group">
            <h3>{{ group.title }}</h3>
            <ul class="chips">
              {% for item in group["items"] %}
              <li>{{ item }}</li>
              {% endfor %}
            </ul>
          </article>
          {% endfor %}
        </div>
      </div>
    </section>
  </main>

  <footer id="contact" class="site-footer">
    <div class="footer-inner">
      <div>
        <p class="eyebrow">Contact</p>
        <h2>Let's discuss biomedical engineering research and product work.</h2>
        <p>{{ data.name }} is a {{ data.role }} based in Vellore, India.</p>
        <div class="footer-actions">
          <a class="button button-primary" href="mailto:{{ data.contact[0].value }}">Email</a>
          <a class="button button-secondary dark-button" href="{{ assets.cv }}" download>Download CV</a>
        </div>
      </div>
      <address class="contact-list">
        {% for item in data.contact %}
          {% if item.href %}
          <a href="{{ item.href }}"><span>{{ item.label }}</span>{{ item.value }}</a>
          {% else %}
          <p><span>{{ item.label }}</span>{{ item.value }}</p>
          {% endif %}
        {% endfor %}
      </address>
    </div>
    <p class="build-note">Generated with Python from the supplied CV and cover letter on {{ generated_on }}.</p>
  </footer>
</body>
</html>"""

CSS_TEMPLATE = """:root {
  color-scheme: light;
  --page: #fbfbf8;
  --surface: #ffffff;
  --ink: #17151f;
  --muted: #6f6a7a;
  --line: #ebe6ef;
  --violet: #7655f6;
  --pink: #ed7fa8;
  --mint: #4aa987;
  --amber: #d88731;
  --deep: #242033;
  --soft-lilac: #f2ecff;
  --soft-rose: #fff0f5;
  --soft-mint: #edf8f2;
  --shadow: 0 22px 60px rgba(36, 32, 51, 0.11);
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

* {
  box-sizing: border-box;
}

html {
  scroll-behavior: smooth;
}

body {
  margin: 0;
  color: var(--ink);
  background:
    linear-gradient(135deg, rgba(242, 236, 255, 0.88), rgba(255, 240, 245, 0.72) 38%, rgba(237, 248, 242, 0.82) 100%),
    var(--page);
  line-height: 1.6;
}

body::before {
  content: "";
  position: fixed;
  inset: 0;
  pointer-events: none;
  background-image: linear-gradient(rgba(23, 21, 31, 0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(23, 21, 31, 0.045) 1px, transparent 1px);
  background-size: 42px 42px;
  mask-image: linear-gradient(to bottom, rgba(0, 0, 0, 0.55), transparent 68%);
}

a {
  color: inherit;
}

.site-header {
  position: sticky;
  top: 18px;
  z-index: 20;
  width: min(1160px, calc(100% - 36px));
  min-height: 72px;
  margin: 18px auto 0;
  padding: 10px 12px;
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 18px;
  background: rgba(255, 255, 255, 0.86);
  border: 1px solid rgba(235, 230, 239, 0.92);
  border-radius: 8px;
  box-shadow: 0 16px 42px rgba(36, 32, 51, 0.09);
  backdrop-filter: blur(16px);
}

.brand,
.nav-action,
.button {
  text-decoration: none;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-weight: 900;
  white-space: nowrap;
}

.brand-mark {
  display: inline-grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 8px;
  color: #ffffff;
  background: var(--deep);
  font-size: 0.88rem;
}

nav {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: clamp(12px, 2.2vw, 30px);
  color: var(--muted);
  font-size: 0.95rem;
  font-weight: 750;
}

nav a {
  text-decoration: none;
}

nav a:hover,
nav a:focus-visible {
  color: var(--violet);
}

.nav-action {
  min-height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 10px 16px;
  border-radius: 8px;
  background: var(--deep);
  color: #ffffff;
  font-weight: 850;
  white-space: nowrap;
}

.hero {
  width: min(1160px, calc(100% - 36px));
  min-height: clamp(610px, 76svh, 760px);
  margin: 22px auto 0;
  display: grid;
  grid-template-columns: minmax(0, 1.02fr) minmax(360px, 0.78fr);
  align-items: center;
  gap: clamp(28px, 5vw, 76px);
  padding: clamp(38px, 6vw, 78px) 0 clamp(52px, 7vw, 88px);
}

.hero-copy-block {
  position: relative;
  z-index: 1;
}

.eyebrow {
  margin: 0 0 12px;
  color: var(--violet);
  font-size: 0.77rem;
  font-weight: 900;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

h1,
h2,
h3,
p {
  overflow-wrap: anywhere;
}

h1 {
  margin: 0;
  max-width: 760px;
  font-size: clamp(3.8rem, 8.2vw, 7.65rem);
  line-height: 0.95;
  letter-spacing: 0;
}

h1 span {
  color: var(--violet);
}

h2 {
  margin: 0;
  max-width: 860px;
  font-size: clamp(2rem, 4.4vw, 4rem);
  line-height: 1.03;
  letter-spacing: 0;
}

h3 {
  margin: 0 0 10px;
  font-size: 1.12rem;
  line-height: 1.24;
  letter-spacing: 0;
}

.kicker {
  max-width: 640px;
  margin: 24px 0 14px;
  color: var(--deep);
  font-size: clamp(1.05rem, 2vw, 1.36rem);
  font-weight: 850;
}

.hero-copy {
  max-width: 660px;
  margin: 0;
  color: var(--muted);
  font-size: clamp(1rem, 1.65vw, 1.17rem);
}

.hero-actions,
.footer-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 30px;
}

.button {
  min-height: 50px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 12px 18px;
  border-radius: 8px;
  border: 1px solid transparent;
  font-weight: 900;
}

.button-primary {
  color: #ffffff;
  background: var(--violet);
  box-shadow: 0 12px 28px rgba(118, 85, 246, 0.28);
}

.button-secondary {
  color: var(--deep);
  background: #ffffff;
  border-color: var(--line);
}

.dark-button {
  color: #ffffff;
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(255, 255, 255, 0.28);
}

.hero-visual {
  position: relative;
  min-height: 520px;
}

.portrait-panel {
  position: absolute;
  inset: 36px 0 22px 38px;
  overflow: hidden;
  border-radius: 8px;
  background: var(--surface);
  border: 1px solid rgba(255, 255, 255, 0.9);
  box-shadow: var(--shadow);
}

.portrait-panel::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, transparent 38%, rgba(23, 21, 31, 0.62));
}

.portrait-panel img {
  width: 100%;
  height: 100%;
  display: block;
  object-fit: cover;
  object-position: center 24%;
}

.availability-badge,
.floating-card {
  position: absolute;
  z-index: 2;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.93);
  border: 1px solid rgba(235, 230, 239, 0.95);
  box-shadow: 0 18px 36px rgba(36, 32, 51, 0.14);
  backdrop-filter: blur(10px);
}

.availability-badge {
  left: 22px;
  bottom: 22px;
  display: inline-flex;
  align-items: center;
  gap: 9px;
  padding: 10px 12px;
  color: var(--deep);
  font-weight: 900;
}

.availability-badge span {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--mint);
  box-shadow: 0 0 0 5px rgba(74, 169, 135, 0.18);
}

.floating-card {
  width: min(230px, 52%);
  padding: 16px;
}

.floating-card strong {
  display: block;
  color: var(--deep);
  font-size: 1.06rem;
}

.floating-card span {
  display: block;
  margin-top: 4px;
  color: var(--muted);
  font-size: 0.92rem;
  line-height: 1.35;
}

.floating-card-top {
  top: 0;
  left: 0;
}

.floating-card-bottom {
  right: 0;
  bottom: 0;
  background: var(--deep);
}

.floating-card-bottom strong,
.floating-card-bottom span {
  color: #ffffff;
}

.section,
.stats-band {
  position: relative;
  padding: clamp(58px, 8vw, 104px) clamp(18px, 4vw, 56px);
}

.section-inner {
  width: min(1160px, 100%);
  margin: 0 auto;
}

.about-section {
  padding-top: clamp(46px, 7vw, 88px);
  padding-bottom: clamp(46px, 7vw, 88px);
}

.about-layout {
  display: grid;
  grid-template-columns: minmax(280px, 0.46fr) minmax(0, 1fr);
  gap: clamp(26px, 5vw, 70px);
  align-items: start;
}

.about-heading {
  position: sticky;
  top: 120px;
  margin-bottom: 0;
}

.about-card {
  padding: clamp(24px, 4vw, 42px);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(235, 230, 239, 0.95);
  box-shadow: var(--shadow);
}

.about-card p {
  margin: 0;
  color: var(--muted);
  font-size: clamp(0.98rem, 1.25vw, 1.08rem);
  line-height: 1.76;
}

.about-card p + p {
  margin-top: 18px;
}

.section-heading {
  margin-bottom: 34px;
}

.center-heading {
  width: min(820px, 100%);
  margin-inline: auto;
  text-align: center;
}

.compact-heading h2 {
  font-size: clamp(1.65rem, 3vw, 2.7rem);
}

.split-heading {
  display: grid;
  grid-template-columns: minmax(0, 0.95fr) minmax(280px, 0.55fr);
  gap: clamp(22px, 4vw, 58px);
  align-items: end;
}

.split-heading > p {
  margin: 0;
  color: var(--muted);
  font-size: 1.02rem;
}

.stats-band {
  padding-top: 18px;
}

.stats-layout {
  display: grid;
  grid-template-columns: minmax(0, 0.75fr) minmax(0, 1.25fr);
  gap: clamp(24px, 4vw, 54px);
  align-items: center;
  padding: clamp(26px, 4vw, 44px);
  background: rgba(255, 255, 255, 0.84);
  border: 1px solid rgba(235, 230, 239, 0.95);
  border-radius: 8px;
  box-shadow: var(--shadow);
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.stat-tile,
.focus-card,
.project-card,
.side-panel,
.skill-group,
.timeline-item {
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid rgba(235, 230, 239, 0.95);
  border-radius: 8px;
  box-shadow: 0 14px 38px rgba(36, 32, 51, 0.07);
}

.stat-tile {
  min-height: 118px;
  padding: 18px;
}

.stat-tile strong {
  display: block;
  color: var(--violet);
  font-size: clamp(1.7rem, 3.5vw, 2.65rem);
  line-height: 1;
}

.stat-tile span {
  display: block;
  margin-top: 8px;
  color: var(--muted);
  font-weight: 800;
  line-height: 1.32;
}

.focus-section {
  background: rgba(255, 255, 255, 0.34);
}

.focus-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}

.focus-card {
  min-height: 240px;
  padding: 24px;
}

.focus-card:nth-child(3n + 1) {
  background: var(--soft-lilac);
}

.focus-card:nth-child(3n + 2) {
  background: var(--soft-rose);
}

.focus-card:nth-child(3n) {
  background: var(--soft-mint);
}

.card-number,
.project-index {
  display: inline-grid;
  place-items: center;
  width: 44px;
  height: 44px;
  margin-bottom: 22px;
  border-radius: 8px;
  background: #ffffff;
  color: var(--violet);
  font-weight: 950;
}

.focus-card p,
.project-card p,
.timeline-item p,
.side-panel p,
.skill-group p,
.site-footer p {
  margin: 0;
  color: var(--muted);
}

.projects-section,
.toolkit-section {
  background: rgba(255, 255, 255, 0.58);
}

.project-list {
  display: grid;
  gap: 16px;
}

.project-card {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr) minmax(250px, 0.42fr);
  gap: 24px;
  padding: clamp(22px, 3vw, 32px);
  align-items: start;
}

.project-index {
  margin: 0;
  background: var(--deep);
  color: #ffffff;
}

.project-funding {
  margin-bottom: 8px !important;
  color: var(--pink) !important;
  font-weight: 900;
}

.tool-list,
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  list-style: none;
  margin: 0;
  padding: 0;
}

.tool-list li,
.chips li {
  padding: 7px 10px;
  border-radius: 999px;
  background: #ffffff;
  border: 1px solid var(--line);
  color: var(--deep);
  font-size: 0.87rem;
  font-weight: 800;
}

.two-column {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(300px, 0.42fr);
  gap: clamp(26px, 5vw, 64px);
  align-items: start;
}

.timeline {
  display: grid;
  gap: 16px;
}

.timeline-item {
  padding: 24px 24px 24px 28px;
  border-left: 5px solid var(--violet);
}

.timeline-item:nth-child(2) {
  border-left-color: var(--pink);
}

.timeline-item:nth-child(3) {
  border-left-color: var(--mint);
}

.timeline-item span,
.education-list span {
  display: block;
  margin-bottom: 8px;
  color: var(--amber);
  font-weight: 900;
  font-size: 0.9rem;
}

.timeline-item .org {
  margin-bottom: 8px;
  color: var(--deep);
  font-weight: 900;
}

.side-panel {
  padding: 26px;
  background: var(--deep);
  color: #ffffff;
  position: sticky;
  top: 112px;
}

.side-panel .eyebrow {
  color: #f1b55c;
}

.side-panel h2,
.side-panel h3 {
  color: #ffffff;
}

.side-panel p {
  color: rgba(255, 255, 255, 0.74);
}

.education-list {
  display: grid;
  gap: 20px;
  margin-top: 24px;
}

.education-list article {
  padding-bottom: 18px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.14);
}

.education-list article:last-child {
  border-bottom: 0;
}

.certification {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.14);
}

.skill-groups {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.skill-group {
  padding: 24px;
}

.skill-group:nth-child(odd) {
  background: #ffffff;
}

.skill-group:nth-child(even) {
  background: var(--soft-lilac);
}

.site-footer {
  position: relative;
  padding: clamp(56px, 8vw, 96px) clamp(18px, 4vw, 56px) 28px;
  background: var(--deep);
  color: #ffffff;
}

.footer-inner {
  width: min(1160px, 100%);
  margin: 0 auto;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(280px, 0.55fr);
  gap: clamp(28px, 5vw, 72px);
  align-items: start;
}

.site-footer .eyebrow {
  color: #f1b55c;
}

.site-footer h2 {
  color: #ffffff;
}

.site-footer p {
  max-width: 640px;
  color: rgba(255, 255, 255, 0.72);
}

.contact-list {
  display: grid;
  gap: 10px;
  font-style: normal;
}

.contact-list a,
.contact-list p {
  display: grid;
  gap: 3px;
  min-height: 72px;
  padding: 14px 16px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.12);
  color: #ffffff;
  text-decoration: none;
}

.contact-list span {
  color: #f1b55c;
  font-size: 0.75rem;
  font-weight: 900;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.build-note {
  width: min(1160px, 100%);
  margin: 32px auto 0 !important;
  color: rgba(255, 255, 255, 0.54) !important;
  font-size: 0.88rem;
}

@media (max-width: 980px) {
  .site-header {
    grid-template-columns: 1fr;
    justify-items: start;
  }

  nav {
    justify-content: flex-start;
  }

  .hero,
  .about-layout,
  .stats-layout,
  .split-heading,
  .two-column,
  .footer-inner {
    grid-template-columns: 1fr;
  }

  .hero {
    min-height: auto;
    padding-top: 54px;
  }

  .hero-visual {
    min-height: 480px;
  }

  .portrait-panel {
    inset: 44px 26px 22px 44px;
  }

  .stats-grid,
  .focus-grid,
  .skill-groups {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .project-card {
    grid-template-columns: 64px minmax(0, 1fr);
  }

  .tool-list {
    grid-column: 2;
  }

  .side-panel,
  .about-heading {
    position: static;
  }
}

@media (max-width: 620px) {
  .site-header,
  .hero,
  .section-inner {
    width: min(100% - 28px, 1160px);
  }

  .site-header {
    top: 10px;
    margin-top: 10px;
  }

  .nav-action,
  .hero-actions,
  .footer-actions,
  .button {
    width: 100%;
  }

  h1 {
    font-size: clamp(3.35rem, 18vw, 4.8rem);
  }

  .hero-visual {
    min-height: 420px;
  }

  .portrait-panel {
    inset: 44px 0 28px 0;
  }

  .floating-card {
    width: min(220px, 72%);
  }

  .floating-card-bottom {
    right: 8px;
  }

  .stats-grid,
  .focus-grid,
  .skill-groups,
  .project-card {
    grid-template-columns: 1fr;
  }

  .tool-list {
    grid-column: auto;
  }

  .project-index {
    margin-bottom: 0;
  }

  .stats-layout,
  .about-card,
  .focus-card,
  .project-card,
  .timeline-item,
  .side-panel,
  .skill-group {
    padding: 20px;
  }
}

@media print {
  .site-header,
  .hero-actions,
  .footer-actions {
    display: none;
  }

  body {
    background: #ffffff;
    color: #000000;
  }

  body::before {
    display: none;
  }

  .hero,
  .section,
  .stats-band,
  .site-footer {
    width: auto;
    min-height: auto;
    margin: 0;
    padding: 24px 0;
    background: #ffffff;
    color: #000000;
  }

  .hero-visual {
    display: none;
  }

  .stat-tile,
  .focus-card,
  .project-card,
  .side-panel,
  .skill-group,
  .timeline-item,
  .stats-layout,
  .contact-list a,
  .contact-list p {
    box-shadow: none;
    break-inside: avoid;
    background: #ffffff;
    color: #000000;
  }
}"""

def build(args: argparse.Namespace) -> Path:
    cv_path = Path(args.cv)
    cover_path = Path(args.cover_letter)
    hero_path = Path(args.hero)
    output_dir = Path(args.output)
    assets_dir = output_dir / "assets"

    cv_text = normalize_text(extract_pdf_text(cv_path))
    cover_text = normalize_text(extract_pdf_text(cover_path))

    output_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(parents=True, exist_ok=True)

    generated_assets = AssetPaths(
        hero="assets/vimal-chander-profile.jpg",
        cv="assets/vimal-chander-cv.pdf",
        cover_letter="assets/vimal-chander-cover-letter.pdf",
    )

    copy_asset(hero_path, output_dir / generated_assets.hero)
    copy_asset(cv_path, output_dir / generated_assets.cv)
    copy_asset(cover_path, output_dir / generated_assets.cover_letter)

    data = portfolio_data(cv_text, cover_text)
    html = render_template(
        HTML_TEMPLATE,
        data=data,
        assets=generated_assets,
        generated_on=date.today().isoformat(),
    )
    css = CSS_TEMPLATE

    (output_dir / "index.html").write_text(html, encoding="utf-8")
    (output_dir / "styles.css").write_text(css, encoding="utf-8")
    (output_dir / "source-extracts.txt").write_text(
        (
            "This file contains raw text extracted from the source CV and cover letter.\n"
            "The portfolio layout is structured manually in create_portfolio.py using this source content.\n\n"
            f"CV source: {cv_path}\n\n{cv_text}\n\n"
            f"Cover letter source: {cover_path}\n\n{cover_text}\n"
        ),
        encoding="utf-8",
    )

    return output_dir / "index.html"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate Vimal Chander's professional portfolio.")
    parser.add_argument("--cv", default=str(DEFAULT_CV), help="Path to the CV PDF.")
    parser.add_argument("--cover-letter", default=str(DEFAULT_COVER_LETTER), help="Path to the cover letter PDF.")
    parser.add_argument("--hero", default=str(DEFAULT_HERO), help="Path to the portfolio hero image.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output directory for the static portfolio.")
    return parser.parse_args()


if __name__ == "__main__":
    portfolio_index = build(parse_args())
    print(f"Portfolio generated: {portfolio_index.resolve()}")
