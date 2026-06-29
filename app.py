
import os
import base64
import json
import time
from typing import Dict, List, Tuple
from flask import Flask, request, jsonify, render_template
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
import urllib.request
import urllib.error

load_dotenv()

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB
app.config['UPLOAD_FOLDER'] = 'uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

API_KEY = (
    os.environ.get('OPENROUTER_API_KEY')
    or os.environ.get('ANTHROPIC_API_KEY')
    or os.environ.get('API_KEY')
)
if not API_KEY:
    raise RuntimeError(
        'Missing API key environment variable.\n'
        'Set OPENROUTER_API_KEY, ANTHROPIC_API_KEY, or API_KEY in a .env file or export it before starting the app.\n'
        'Example .env:\n'
        '  OPENROUTER_API_KEY=sk-or-v1-...\n'
        'Then run: python app.py'
    )

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


def get_api_provider() -> str:
    if API_KEY.startswith('sk-or-'):
        return 'openrouter'
    if API_KEY.startswith('sk-ant-'):
        return 'anthropic'
    return 'openrouter' if API_KEY.startswith('sk-') else 'anthropic'


def get_api_url() -> str:
    if get_api_provider() == 'openrouter':
        return 'https://openrouter.ai/api/v1/chat/completions'
    return 'https://api.anthropic.com/v1/messages'


def get_api_headers() -> Dict[str, str]:
    if get_api_provider() == 'openrouter':
        return {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {API_KEY}'
        }
    return {
        'Content-Type': 'application/json',
        'anthropic-version': '2023-06-01',
        'x-api-key': API_KEY
    }


def get_api_model() -> str:
    return 'gpt-4o-mini' if get_api_provider() == 'openrouter' else 'claude-sonnet-4-6'


class APIServiceError(Exception):
    def __init__(self, status_code: int, error_type: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.error_type = error_type
        self.message = message


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def image_to_base64(image_path: str) -> Tuple[str, str]:
    ext = image_path.rsplit('.', 1)[1].lower()
    mime_map = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg',
                'png': 'image/png', 'gif': 'image/gif', 'webp': 'image/webp'}
    mime = mime_map.get(ext, 'image/jpeg')
    with open(image_path, 'rb') as f:
        data = base64.b64encode(f.read()).decode('utf-8')
    return data, mime


def call_claude_vision(image_path: str, task: str) -> str:
    """Call the configured model endpoint with vision prompt content."""
    img_data, mime = image_to_base64(image_path)

    prompts = {
        "caption": (
            "You are an advanced image captioning AI combining computer vision "
            "and natural language processing (like a ResNet encoder + transformer decoder). "
            "Generate ONE precise, descriptive caption for this image. "
            "The caption should be 1-2 sentences, rich in visual detail, mentioning objects, "
            "scene, actions, colors, and mood. Do not use bullet points. Just the caption text."
        ),
        "detailed": (
            "You are an AI vision system. Provide a detailed description of this image including:\n"
            "1. Main subject(s)\n2. Background/setting\n3. Colors and lighting\n"
            "4. Actions or relationships\n5. Overall mood/atmosphere\n"
            "Keep it structured and thorough."
        ),
        "tags": (
            "You are a computer vision model (ResNet-style classifier). "
            "Extract semantic tags/labels from this image. "
            "Return ONLY a JSON array of 8-15 single-word or short phrase tags, "
            "ordered from most prominent to least. Example: [\"dog\", \"outdoor\", \"sunny\"]. "
            "Return only the JSON array, nothing else."
        ),
        "features": (
            "You are a deep learning feature extractor simulating a ResNet-50 backbone. "
            "Analyze this image and return a JSON object with these keys:\n"
            "- dominant_objects: list of top 5 detected objects with confidence 0-1\n"
            "- scene_type: string (indoor/outdoor/urban/nature/etc)\n"
            "- color_palette: list of 5 dominant colors as hex codes\n"
            "- estimated_depth: string (shallow/medium/deep perspective)\n"
            "- texture_complexity: number 1-10\n"
            "- visual_sentiment: string\n"
            "Return only valid JSON."
        )
    }

    prompt = prompts.get(task, prompts["caption"])
    payload = json.dumps({
        "model": get_api_model(),
        "max_tokens": 1000,
        "messages": [{
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{mime};base64,{img_data}",
                        "detail": "auto"
                    }
                },
                {"type": "text", "text": prompt}
            ]
        }]
    }).encode('utf-8')

    req = urllib.request.Request(
        get_api_url(),
        data=payload,
        headers=get_api_headers(),
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            return extract_response_text(result)
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        # Try to parse structured JSON error from the provider
        try:
            err = json.loads(error_body)
            err_info = err.get('error') or err
            err_type = err_info.get('type') if isinstance(err_info, dict) else None
            err_message = None
            if isinstance(err_info, dict):
                # common nested message location
                err_message = err_info.get('message') or err_info.get('error') or err_info.get('detail')
            if not err_message and isinstance(err, dict):
                err_message = err.get('message') or err.get('error') or err.get('detail')
            if not err_message:
                err_message = error_body
        except Exception:
            err_type = None
            err_message = error_body

        raise APIServiceError(e.code, err_type or 'api_error', err_message)


def extract_response_text(result: Dict) -> str:
    if not isinstance(result, dict):
        return str(result)

    if isinstance(result.get('completion'), str):
        return result['completion']

    if isinstance(result.get('output'), str):
        return result['output']

    if 'content' in result:
        content = result['content']
        if isinstance(content, str):
            return content
        if isinstance(content, list) and len(content) > 0:
            first = content[0]
            if isinstance(first, dict):
                if isinstance(first.get('text'), str):
                    return first['text']
                if isinstance(first.get('content'), str):
                    return first['content']
            return str(first)

    if isinstance(result.get('choices'), list) and result['choices']:
        choice = result['choices'][0]
        if isinstance(choice, dict):
            message = choice.get('message')
            if isinstance(message, dict):
                content = message.get('content')
                if isinstance(content, str):
                    return content
            if isinstance(choice.get('text'), str):
                return choice['text']
            if isinstance(choice.get('completion'), str):
                return choice['completion']

    return json.dumps(result)


def parse_tags(raw_tags: str) -> List[str]:
    raw_tags = raw_tags.strip()
    try:
        return json.loads(raw_tags)
    except Exception:
        return [t.strip().strip('"') for t in raw_tags.strip('[]').split(',') if t.strip()]


def parse_features(raw_features: str) -> Dict:
    clean = raw_features.strip()
    if clean.startswith('```'):
        clean = clean.split('```')[1]
        if clean.startswith('json'):
            clean = clean[4:]
    try:
        return json.loads(clean.strip())
    except Exception:
        return {
            'dominant_objects': [],
            'scene_type': 'unknown',
            'color_palette': [],
            'estimated_depth': 'medium',
            'texture_complexity': 5,
            'visual_sentiment': 'neutral'
        }


def process_image(filepath: str) -> Dict:
    # Real API path
    caption = call_claude_vision(filepath, 'caption')
    detailed = call_claude_vision(filepath, 'detailed')
    tags = parse_tags(call_claude_vision(filepath, 'tags'))
    features = parse_features(call_claude_vision(filepath, 'features'))
    return {
        'success': True,
        'caption': caption,
        'detailed_description': detailed,
        'tags': tags,
        'features': features,
        'model': 'Claude Vision (ResNet-inspired encoder + Transformer decoder)'
    }


def mock_process_image(filepath: str) -> Dict:
    """Return a canned/mock response for development without API calls."""
    return {
        'success': True,
        'caption': 'A person holding a colorful umbrella walking down a rainy city street.',
        'detailed_description': (
            'Main subject: a person with a red coat holding a multicolored umbrella. '
            'Background: wet pavement, blurred city lights, light reflections. Mood: rainy, contemplative.'
        ),
        'tags': ['person', 'umbrella', 'rain', 'city', 'street', 'reflection', 'night'],
        'features': {
            'dominant_objects': [{'name': 'person', 'confidence': 0.98}, {'name': 'umbrella', 'confidence': 0.95}],
            'scene_type': 'urban',
            'color_palette': ['#c62828', '#263238', '#ffeb3b', '#455a64', '#90a4ae'],
            'estimated_depth': 'medium',
            'texture_complexity': 4,
            'visual_sentiment': 'neutral'
        },
        'model': 'mock-vision-model'
    }


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/caption', methods=['POST'])
def caption_image():
    """Main endpoint: upload image → get caption + tags + features."""
    if 'image' not in request.files:
        return jsonify({'error': 'No image provided'}), 400

    file = request.files['image']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Use PNG, JPG, JPEG, GIF, or WEBP.'}), 400

    filename = f"{int(time.time())}_{secure_filename(file.filename)}"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    try:
        mock_flag = (request.args.get('mock') == '1') or (os.environ.get('MOCK_MODE') == '1')
        result = mock_process_image(filepath) if mock_flag else process_image(filepath)
        if os.path.exists(filepath):
            os.remove(filepath)
        return jsonify(result)
    except APIServiceError as ase:
        if os.path.exists(filepath):
            os.remove(filepath)
        status = ase.status_code if isinstance(ase.status_code, int) and 100 <= ase.status_code <= 599 else 400
        # For billing/credit issues, surface a clearer message and 402 status when possible
        if ase.status_code == 400 and 'credit' in (ase.message or '').lower():
            return jsonify({'error': 'Billing/credit issue: ' + ase.message, 'type': ase.error_type}), 402
        return jsonify({'error': ase.message, 'type': ase.error_type}), status
    except Exception as e:
        if os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({'error': str(e)}), 500


@app.route('/api/caption-url', methods=['POST'])
def caption_from_url():
    """Caption an image from a URL."""
    data = request.get_json()
    if not data or 'url' not in data:
        return jsonify({'error': 'No URL provided'}), 400

    url = data['url']
    ext = url.split('?')[0].rsplit('.', 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        ext = 'jpg'

    filename = f"{int(time.time())}_url_image.{ext}"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    mock_flag = (request.args.get('mock') == '1') or (os.environ.get('MOCK_MODE') == '1')
    if not mock_flag:
        try:
            urllib.request.urlretrieve(url, filepath)
        except Exception as e:
            return jsonify({'error': f'Failed to download image: {str(e)}'}), 400

    try:
        mock_flag = (request.args.get('mock') == '1') or (os.environ.get('MOCK_MODE') == '1')
        result = mock_process_image(filepath) if mock_flag else process_image(filepath)
        if os.path.exists(filepath):
            os.remove(filepath)
        return jsonify(result)
    except APIServiceError as ase:
        if os.path.exists(filepath):
            os.remove(filepath)
        status = ase.status_code if isinstance(ase.status_code, int) and 100 <= ase.status_code <= 599 else 400
        if ase.status_code == 400 and 'credit' in (ase.message or '').lower():
            return jsonify({'error': 'Billing/credit issue: ' + ase.message, 'type': ase.error_type}), 402
        return jsonify({'error': ase.message, 'type': ase.error_type}), status
    except Exception as e:
        if os.path.exists(filepath):
            os.remove(filepath)
        return jsonify({'error': str(e)}), 500


@app.route('/api/health')
def health():
    provider = get_api_provider()
    return jsonify({'status': 'ok', 'provider': provider, 'model': get_api_model()})


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
