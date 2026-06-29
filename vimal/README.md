# Vimal Chander Portfolio Generator

This project generates a static professional portfolio from the supplied CV and cover letter PDFs.

## Generate the portfolio

```powershell
python create_portfolio.py
```

The generated site is written to:

```text
portfolio/index.html
```

The script also copies the CV, cover letter, and hero image into `portfolio/assets/` and writes the raw PDF text extraction to `portfolio/source-extracts.txt`.

## Custom source files

```powershell
python create_portfolio.py --cv "C:\path\to\cv.pdf" --cover-letter "C:\path\to\cover-letter.pdf" --hero "assets\biomechanics-hero.png"
```

## Python packages

The script has no required third-party dependency for generating the portfolio. If `PyPDF2` is installed, it also writes raw PDF text extraction to `portfolio/source-extracts.txt`; otherwise it still generates the site from the structured content in `create_portfolio.py`.
