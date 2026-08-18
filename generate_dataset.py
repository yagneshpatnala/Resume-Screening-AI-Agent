"""Generate synthetic resumes (PDF, DOCX, TXT) and test fixtures.

Creates 10 synthetic candidate resumes matching PRD §16 specifications.
All profiles are strictly fictional and clearly marked.
"""

from pathlib import Path
import docx
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

DATA_DIR = Path("data/resumes")
FIXTURES_DIR = Path("tests/fixtures")

DATA_DIR.mkdir(parents=True, exist_ok=True)
FIXTURES_DIR.mkdir(parents=True, exist_ok=True)


def create_pdf(file_path: Path, title: str, lines: list[str]):
    """Create a clean, text-extractable PDF document using ReportLab."""
    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ResumeTitle",
        parent=styles["Heading1"],
        fontSize=16,
        leading=20,
        spaceAfter=10,
    )
    body_style = ParagraphStyle(
        "ResumeBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        spaceAfter=4,
    )
    disclaimer_style = ParagraphStyle(
        "ResumeDisclaimer",
        parent=styles["Italic"],
        fontSize=8,
        leading=10,
        textColor="#666666",
        spaceAfter=8,
    )

    story = [
        Paragraph(title, title_style),
        Paragraph("[Fictional Candidate Profile for Technical Evaluation]", disclaimer_style),
        Spacer(1, 6),
    ]

    for line in lines:
        if line.startswith("## ") or line.isupper() or line.endswith(":"):
            story.append(Spacer(1, 4))
            heading = line.replace("## ", "")
            story.append(Paragraph(f"<b>{heading}</b>", body_style))
        else:
            story.append(Paragraph(line, body_style))

    doc.build(story)


def create_docx(file_path: Path, title: str, lines: list[str]):
    """Create a formatted DOCX document using python-docx."""
    doc = docx.Document()
    doc.add_heading(title, level=1)
    doc.add_paragraph("[Fictional Candidate Profile for Technical Evaluation]")

    for line in lines:
        if line.startswith("## ") or line.isupper() or line.endswith(":"):
            doc.add_heading(line.replace("## ", "").rstrip(":"), level=2)
        elif line.startswith("- "):
            doc.add_paragraph(line[2:], style="List Bullet")
        else:
            doc.add_paragraph(line)

    doc.save(str(file_path))


def create_txt(file_path: Path, title: str, lines: list[str]):
    """Create a clean UTF-8 plain text resume."""
    content = [
        title,
        "[Fictional Candidate Profile for Technical Evaluation]",
        "=" * 50,
        "",
    ]
    content.extend(lines)
    file_path.write_text("\n".join(content), encoding="utf-8")


CANDIDATES = [
    {
        "filename": "candidate_01_alice_chen.pdf",
        "format": "pdf",
        "name": "Alice Chen",
        "title": "Alice Chen - Lead Machine Learning Engineer",
        "lines": [
            "Email: alice.chen@example.com | Phone: 555-0101 | San Francisco, CA",
            "Summary: Senior ML Engineer with 5.5 years of industry experience specializing in PyTorch, NLP, and scalable ML systems.",
            "Technical Skills: Python, PyTorch, Natural Language Processing, Transformers, Machine Learning, Deep Learning, Docker, SQL, Git, AWS, MLflow",
            "Experience:",
            "Senior Machine Learning Engineer | NeuralScale AI (2021 - Present | 3.5 years)",
            "- Architected and deployed production NLP transformer pipelines in PyTorch handling 20M daily inferences.",
            "- Containerized microservices using Docker and orchestrated deployments on AWS ECS.",
            "- Optimized model latency by 45% using TensorRT and model quantization techniques.",
            "Machine Learning Engineer | Apex Analytics (2019 - 2021 | 2.0 years)",
            "- Built end-to-end supervised machine learning models in Python, Scikit-Learn, and PyTorch for customer intent classification.",
            "- Implemented automated CI/CD pipelines and SQL data extraction jobs.",
            "Education: M.S. in Computer Science, Stanford University (2019)",
            "Certifications: AWS Certified Machine Learning - Specialty",
            "Projects: Developed open-source high-throughput LLM serving framework on GitHub (1.2k stars).",
        ],
    },
    {
        "filename": "candidate_02_bob_smith.docx",
        "format": "docx",
        "name": "Bob Smith",
        "title": "Bob Smith - Senior Backend Software Engineer",
        "lines": [
            "Email: bob.smith@example.com | Phone: 555-0102 | Seattle, WA",
            "Summary: Senior Software Engineer with 6.0 years of experience building high-throughput distributed backend systems. Strong Python and infrastructure skills, seeking to transition deeper into ML.",
            "Technical Skills: Python, Go, Java, Docker, Kubernetes, SQL, PostgreSQL, Git, AWS, CI/CD, Linux, Redis, Kafka",
            "Experience:",
            "Staff Backend Engineer | CloudScale Networks (2021 - Present | 3.5 years)",
            "- Led backend architecture and microservice design in Python and Go, handling 50k requests/sec.",
            "- Managed Kubernetes clusters on AWS and maintained CI/CD automated deployment pipelines.",
            "Software Engineer | Enterprise Data Corp (2018 - 2021 | 2.5 years)",
            "- Designed relational SQL schemas, REST APIs in FastAPI, and caching layers with Redis.",
            "- Collaborated with data scientists to package baseline ML scripts into Docker containers.",
            "Education: B.S. in Software Engineering, University of Washington (2018)",
            "Certifications: Certified Kubernetes Administrator (CKA)",
            "Projects: Distributed task queue engine written in Python and asyncio.",
        ],
    },
    {
        "filename": "candidate_03_carol_danvers.pdf",
        "format": "pdf",
        "name": "Carol Danvers",
        "title": "Carol Danvers - NLP Research & Applied ML Engineer",
        "lines": [
            "Email: carol.danvers@example.com | Phone: 555-0103 | Boston, MA",
            "Summary: Applied ML Engineer with 4.0 years of specialized experience in Natural Language Processing, LLM fine-tuning, and PyTorch architectures.",
            "Technical Skills: Python, PyTorch, NLP, Transformers, Large Language Models, Machine Learning, Docker, SQL, Git, HuggingFace, Scikit-Learn",
            "Experience:",
            "Applied NLP Engineer | TextGen Innovations (2022 - Present | 2.5 years)",
            "- Fine-tuned Llama and Mistral transformer models using LoRA/QLoRA in PyTorch for specialized domain tasks.",
            "- Built vector retrieval semantic search pipelines and deployed containerized REST APIs via Docker.",
            "Machine Learning Engineer | Linguistix AI (2020 - 2022 | 1.5 years)",
            "- Trained BERT-based classification models in PyTorch with 94% F1-score.",
            "- Conducted extensive error analysis and tokenization optimizations in Python.",
            "Education: M.S. in Artificial Intelligence, MIT (2020) | B.S. in Computer Science (2018)",
            "Projects: Contributor to HuggingFace Transformers library; built open-source document retrieval assistant.",
        ],
    },
    {
        "filename": "candidate_04_david_miller.txt",
        "format": "txt",
        "name": "David Miller",
        "title": "David Miller - IT Systems Administrator & Technical Support",
        "lines": [
            "Email: david.miller@example.com | Phone: 555-0104 | Austin, TX",
            "Summary: IT Systems Administrator with 4.0 years of experience in network management, desktop support, and hardware administration.",
            "Technical Skills: Windows Server, Linux, Bash, Active Directory, Network Administration, Hardware Troubleshooting, Basic Python, Help Desk",
            "Experience:",
            "Systems Administrator | LoneStar Tech Solutions (2021 - Present | 3.0 years)",
            "- Administered enterprise Windows and Linux servers, managing Active Directory and user permissions.",
            "- Automated basic routine system maintenance tasks using Bash and small Python scripts.",
            "IT Support Specialist | Austin Digital (2019 - 2021 | 1.0 year)",
            "- Provided Tier 2 hardware, networking, and software support across 500+ workstations.",
            "Education: Associate Degree in Information Technology, Austin Community College (2019)",
            "Certifications: CompTIA Network+, CompTIA Security+",
        ],
    },
    {
        "filename": "candidate_05_eva_martinez.pdf",
        "format": "pdf",
        "name": "Eva Martinez",
        "title": "Eva Martinez - Senior Data Analyst & BI Specialist",
        "lines": [
            "Email: eva.martinez@example.com | Phone: 555-0105 | Chicago, IL",
            "Summary: Data Analyst with 4.5 years of experience in exploratory data analysis, SQL database modeling, and predictive dashboarding.",
            "Technical Skills: Python, SQL, Tableau, PowerBI, Excel, Scikit-Learn, Machine Learning, Statistical Analysis, Git",
            "Experience:",
            "Senior Data Analyst | Horizon Financial Group (2021 - Present | 3.5 years)",
            "- Authored complex SQL queries and automated reporting dashboards for executive leadership.",
            "- Built predictive regression models in Python (Pandas, Scikit-Learn) to forecast monthly revenue trends.",
            "Data Analyst | Midwest Retail Insights (2019 - 2021 | 1.0 year)",
            "- Cleaned customer transaction datasets and generated interactive visualizations in Tableau.",
            "Education: B.S. in Statistics and Economics, Northwestern University (2019)",
            "Projects: Customer churn exploratory data analysis and logistic regression model in Python.",
        ],
    },
    {
        "filename": "candidate_06_frank_wright.docx",
        "format": "docx",
        "name": "Frank Wright",
        "title": "Frank Wright - Senior Frontend React Developer",
        "lines": [
            "Email: frank.wright@example.com | Phone: 555-0106 | New York, NY",
            "Summary: Frontend Web Developer with 5.0 years of experience building modern, responsive user interfaces using React, TypeScript, and Next.js.",
            "Technical Skills: JavaScript, TypeScript, React, Next.js, HTML5, CSS3, TailwindCSS, Redux, Webpack, Git, Figma",
            "Experience:",
            "Senior Frontend Engineer | PixelCraft UI (2022 - Present | 2.5 years)",
            "- Architected design systems and client-side web applications in TypeScript and React.",
            "- Implemented state management, accessibility compliance, and performance optimizations.",
            "Frontend Developer | Metro Web Studio (2019 - 2022 | 2.5 years)",
            "- Built Single Page Applications (SPAs) integrating RESTful backend APIs.",
            "Education: B.A. in Digital Arts & Design, NYU (2019)",
            "Projects: Created UI component library with over 50,000 monthly NPM downloads.",
        ],
    },
    {
        "filename": "candidate_07_grace_hopper.pdf",
        "format": "pdf",
        "name": "Grace Hopper",
        "title": "Grace Hopper - Principal Machine Learning & MLOps Engineer",
        "lines": [
            "Email: grace.hopper@example.com | Phone: 555-0107 | San Jose, CA",
            "Summary: Full-lifecycle Machine Learning & MLOps Engineer with 6.0 years of experience building, deploying, and monitoring transformer models and scalable ML pipelines.",
            "Technical Skills: Python, PyTorch, Natural Language Processing, Machine Learning, Deep Learning, Docker, Kubernetes, SQL, Git, AWS, MLOps, MLflow, CI/CD, FastStream",
            "Experience:",
            "Lead MLOps / ML Engineer | Apex Deep Systems (2021 - Present | 3.5 years)",
            "- Engineered end-to-end ML lifecycle for production PyTorch NLP models served across Kubernetes clusters on AWS.",
            "- Built continuous training pipelines with MLflow, reducing retraining turnaround time from 2 days to 3 hours.",
            "- Containerized services with Docker and automated testing and canary deployment via CI/CD.",
            "Senior Machine Learning Engineer | DataCore Systems (2018 - 2021 | 2.5 years)",
            "- Developed deep learning architectures for semantic classification and entity extraction.",
            "- Managed distributed SQL databases and feature stores.",
            "Education: Ph.D. in Computer Engineering, UC Berkeley (2018)",
            "Certifications: AWS Certified Solutions Architect - Professional, AWS Machine Learning Specialty",
            "Projects: Creator of popular open-source automated model benchmarking tool.",
        ],
    },
    {
        "filename": "candidate_08_harry_potter.txt",
        "format": "txt",
        "name": "Harry Potter",
        "title": "Harry Potter - Junior Machine Learning Engineer / Recent Graduate",
        "lines": [
            "Email: harry.potter@example.com | Phone: 555-0108 | London, UK",
            "Summary: Highly motivated recent graduate with 0.5 years of industry internship experience in Machine Learning and PyTorch. Strong academic foundation in NLP and deep learning.",
            "Technical Skills: Python, PyTorch, Natural Language Processing, Machine Learning, Deep Learning, Docker, SQL, Git, NumPy, Scikit-Learn",
            "Experience:",
            "Machine Learning Intern | MagicData Labs (Jan 2024 - Jun 2024 | 0.5 years)",
            "- Trained baseline NLP classification models in PyTorch using HuggingFace transformers.",
            "- Packaged model inference scripts into Docker containers and pushed to registry.",
            "- Wrote SQL scripts to clean and aggregate academic benchmark datasets.",
            "Education: B.S. in Computer Science, University College London (Graduated Dec 2023, First Class Honours)",
            "Academic Projects: Built real-time sentiment analysis web service using PyTorch, FastAPI, and Docker as final capstone thesis.",
        ],
    },
    {
        "filename": "candidate_09_isabel_torres.pdf",
        "format": "pdf",
        "name": "Isabel Torres",
        "title": "Isabel Torres - Senior DevOps & Cloud Infrastructure Engineer",
        "lines": [
            "Email: isabel.torres@example.com | Phone: 555-0109 | Denver, CO",
            "Summary: Senior DevOps Engineer with 5.0 years of experience managing enterprise cloud infrastructure, Kubernetes clusters, and automated CI/CD pipelines.",
            "Technical Skills: Python, Docker, Kubernetes, AWS, Terraform, CI/CD, Linux, Bash, SQL, Git, Prometheus, Grafana, Ansible",
            "Experience:",
            "Senior DevOps Engineer | CloudPulse Systems (2021 - Present | 3.5 years)",
            "- Architected multi-region AWS cloud infrastructure using Terraform and Ansible.",
            "- Maintained production Kubernetes clusters and CI/CD pipelines for 40+ engineering teams.",
            "DevOps Engineer | RockyMountain Tech (2019 - 2021 | 1.5 years)",
            "- Automated deployment of containerized Docker applications and configured observability dashboards.",
            "- Wrote Python and Bash automation scripts for server provisioning and database backups.",
            "Education: B.S. in Computer Engineering, University of Colorado Boulder (2019)",
            "Certifications: AWS Certified Solutions Architect, Certified Kubernetes Administrator (CKA)",
        ],
    },
    {
        "filename": "candidate_10_james_wilson.pdf",
        "format": "pdf",
        "name": "James Wilson",
        "title": "Dr. James Wilson - NLP Research Scientist",
        "lines": [
            "Email: james.wilson@example.com | Phone: 555-0110 | Pittsburgh, PA",
            "Summary: Postdoctoral AI Research Scientist with 4.0 years of research experience in theoretical NLP, transformer attention mechanisms, and PyTorch model experimentation.",
            "Technical Skills: Python, PyTorch, Natural Language Processing, Machine Learning, Deep Learning, Transformers, Research Experimentation, Mathematical Modeling, Git",
            "Experience:",
            "Postdoctoral Researcher | Carnegie Mellon University Language Technologies (2022 - Present | 2.5 years)",
            "- Researched novel transformer attention mechanisms in PyTorch, publishing 4 papers in ACL and NeurIPS.",
            "- Experimented with low-resource NLP tokenization and cross-lingual representation learning.",
            "Graduate Student Researcher | CMU (2020 - 2022 | 1.5 years)",
            "- Developed deep neural networks for question answering and syntactic parsing in Python.",
            "Education: Ph.D. in Language and Information Technologies, CMU (2022) | B.S. in Mathematics & Computer Science (2018)",
            "Publications: First author on 5 top-tier peer-reviewed AI/NLP papers.",
            "Note: Academic research focus; limited industry containerization/Docker deployment experience.",
        ],
    },
]


def create_fixtures():
    """Create test fixture files in tests/fixtures/."""
    # 1. sample.txt
    sample_txt = FIXTURES_DIR / "sample.txt"
    sample_txt.write_text(
        "Jane Doe\nEmail: jane@example.com\nSkills: Python, Machine Learning\nExperience: 3 years as ML Engineer.\nEducation: B.S. in CS.",
        encoding="utf-8",
    )

    # 2. sample.pdf
    sample_pdf = FIXTURES_DIR / "sample.pdf"
    create_pdf(
        sample_pdf,
        "Jane Doe",
        [
            "Email: jane@example.com",
            "Skills: Python, Machine Learning, PyTorch, Docker",
            "Experience: 3 years building ML models.",
            "Education: B.S. in Computer Science.",
        ],
    )

    # 3. sample.docx
    sample_docx = FIXTURES_DIR / "sample.docx"
    create_docx(
        sample_docx,
        "Jane Doe",
        [
            "Email: jane@example.com",
            "Skills: Python, Machine Learning, PyTorch",
            "Experience: 3 years of ML engineering.",
            "Education: B.S. in CS.",
        ],
    )

    # 4. empty.txt
    empty_txt = FIXTURES_DIR / "empty.txt"
    empty_txt.write_text("", encoding="utf-8")

    # 5. whitespace.txt
    whitespace_txt = FIXTURES_DIR / "whitespace.txt"
    whitespace_txt.write_text("   \n\n\t   \n  ", encoding="utf-8")

    # 6. corrupted.pdf
    corrupted_pdf = FIXTURES_DIR / "corrupted.pdf"
    corrupted_pdf.write_bytes(b"%PDF-1.4 Corrupted content that cannot be parsed by pypdf")

    # 7. unsupported.xyz
    unsupported = FIXTURES_DIR / "unsupported.xyz"
    unsupported.write_text("Unsupported file format content", encoding="utf-8")


def main():
    print("Generating 10 synthetic candidate resumes in data/resumes/...")
    for cand in CANDIDATES:
        path = DATA_DIR / cand["filename"]
        fmt = cand["format"]
        if fmt == "pdf":
            create_pdf(path, cand["title"], cand["lines"])
        elif fmt == "docx":
            create_docx(path, cand["title"], cand["lines"])
        elif fmt == "txt":
            create_txt(path, cand["title"], cand["lines"])
        print(f"Created: {path}")

    print("\nGenerating test fixtures in tests/fixtures/...")
    create_fixtures()
    print("Test fixtures generated successfully.")


if __name__ == "__main__":
    main()
