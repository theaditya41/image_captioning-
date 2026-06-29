# Image Captioning AI

Combines computer vision (ResNet-style encoder) + NLP (Transformer decoder) via Claude Vision API.

## Setup

```bash
pip install -r requirements.txt
```

Create a `.env` file in the project root with:

```text
ANTHROPIC_API_KEY=your_key_here
```

Then run:

```bash
python app.py
```

Open http://localhost:5000

## File Structure

```
├── app.py                  # Flask backend + Claude Vision API
├── templates/
│   └── index.html          # Main UI
├── static/
│   ├── css/style.css       # Styles
│   └── js/app.js           # Frontend logic
└── requirements.txt
```

## Features
- Upload image or paste URL
- ResNet-inspired feature extraction (via Claude Vision)
- Transformer decoder caption generation
- Semantic tag labeling
- Color palette + scene analysis
- Export results as JSON
