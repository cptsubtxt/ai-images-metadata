import os
import argparse
import json
import re
import shutil
from exiftool import ExifToolHelper
import logging
from datetime import datetime
import base64
from io import BytesIO
from PIL import Image
from langchain_ollama import OllamaLLM

# Configuration
DEFAULT_KEYWORD_COUNT = 5
MODEL = "llava"
TONE = "concise,professional"
TEMP = 0.5
LANGUAGE = "en"  # "en" or "de"
THINKING = None  # None: model default, False: answer directly, True: reason first (slow)
MAX_IMAGE_SIZE = None  # Longest edge in pixels sent to the model, None: original size
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(SCRIPT_DIR, "aim_config.json")
RESULTS_DIR = SCRIPT_DIR  # Results file is written next to this script


def load_config():
    """Loads configuration from a JSON file."""
    config = {"keyword_count": DEFAULT_KEYWORD_COUNT, "model": MODEL, "temperature": TEMP, "tone": TONE, "language": LANGUAGE, "thinking": THINKING, "max_image_size": MAX_IMAGE_SIZE, "exiftool_path": None}
    try:
        with open(CONFIG_FILE, "r") as f:
            loaded_config = json.load(f)
        config.update(loaded_config)  # Update default config with loaded values
    except FileNotFoundError:
        save_config(config)  # Create default config file if not exists
    return config


def save_config(config):
    """Saves configuration to a JSON file."""
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=4)


def convert_to_base64(pil_image):
    """
    Convert PIL images to Base64 encoded strings
    :param pil_image: PIL image
    :return: Re-sized Base64 string
    """
    buffered = BytesIO()
    pil_image.save(buffered, format="JPEG")  # You can change the format if needed
    img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
    return img_str


def plt_img_base64(img_base64):
    """
    Display base64 encoded string as image.
    Only works inside a Jupyter/IPython environment. When aim.py is called
    from a plain shell (e.g. from a darktable Lua script), IPython may not
    even be installed - in that case this silently does nothing instead of
    crashing the whole run.
    """
    try:
        from IPython import get_ipython
        from IPython.display import HTML, display
    except ImportError:
        return
    # Outside a notebook, display() would print "<IPython.core.display.HTML object>"
    # to stdout and corrupt the --json output. Only display inside Jupyter.
    ip = get_ipython()
    if ip is None or ip.__class__.__name__ != "ZMQInteractiveShell":
        return
    image_html = f'<img src="data:image/jpeg;base64,{img_base64}" />'
    display(HTML(image_html))


def get_ollama_response(image_path, prompt_template, temperature=0.7, model_name=MODEL, thinking=THINKING, max_image_size=MAX_IMAGE_SIZE):
    """Invokes Ollama to get image information with temperature control."""
    try:
        logging.info(f"Attempting to get Ollama response for image: {image_path}")
        with open(image_path, "rb") as image_file:
            pil_image = Image.open(image_file)
            if max_image_size:
                pil_image.thumbnail((max_image_size, max_image_size))  # in memory only, never enlarges
            image_b64 = convert_to_base64(pil_image)

        plt_img_base64(image_b64)

        llm = OllamaLLM(model=model_name, temperature=temperature, reasoning=thinking)  # Set temperature directly here
        llm_with_image_context = llm.bind(images=[image_b64])
        llm_response = llm_with_image_context.invoke(prompt_template)

        logging.info("Successfully received response from Ollama.")
        return llm_response.strip()
    except Exception as e:
        logging.error(f"Error processing image {image_path} with Ollama: {e}")
        return None


def extract_keywords(keywords_string):
    """
    Extracts keywords from a string starting with "Keywords: ".

    Args:
        keywords_string: The string containing keywords.

    Returns:
        A list of keywords.
    """
    if keywords_string.startswith("Keywords: "):
        keywords = keywords_string.replace("Keywords: ", "").strip().split(",")
        return [keyword.strip() for keyword in keywords]  # Remove extra spaces
    else:
        return []


def build_prompt_de(config):
    """German prompt. The field labels stay English because parse_response() looks for them."""
    count = config['keyword_count']
    # The example must show the requested number of keywords (up to the 8 available here)
    example_keywords = ["Radfahrer", "Kreuzung", "Regen", "Ampel", "Auto", "Straße", "Regenjacke", "Verkehr"][:count]
    return f"""Du bist Bildredakteur einer Nachrichtenagentur. Schreibe Metadaten zu diesem Foto. Antworte nur auf Deutsch. Ton: {config['tone']}.

Regeln:
- Nenne nur, was eindeutig zu sehen ist. Lass Unsicheres weg.
- Bist du bei einer Art oder einem Gegenstand unsicher, nimm den allgemeinen Begriff.
- Keine Stimmungen, keine Wertungen, keine Vermutungen über Anlass, Ort oder Beziehungen.
- Schreibe nicht über das Bild selbst, sondern über das, was zu sehen ist.

- Headline: höchstens 8 Wörter.
- Description: ein bis zwei kurze Sätze, zusammen höchstens 30 Wörter.
- Keywords: genau {count} Substantive, durch Kommas getrennt.

Beispiel für ein anderes Foto:
Headline: Radfahrer überquert nasse Kreuzung
Description: Ein Radfahrer mit gelber Regenjacke fährt über eine nasse Kreuzung. Im Hintergrund warten zwei Autos an der Ampel.
Keywords: {', '.join(example_keywords)}

Schreibe jetzt Headline, Description und Keywords für das gezeigte Foto:"""


def build_prompt(config):
    """Builds the prompt for the vision model from the configuration."""
    language = config.get('language', LANGUAGE)
    if language == "de":
        return build_prompt_de(config)
    if language != "en":
        raise ValueError(f"Unsupported language in config: {language!r} (use \"en\" or \"de\")")
    tone = config['tone'].split(',')
    return f"""
        You are a professional photojournalist. Analyze the following image and generate metadata with a {tone[0]} and {tone[1]} tone:

        Headline: Create a short, impactful title that captures the subject of the image. Don't exeed over 8 words.
        Description: Write a concise and informative summary as a photographer that describes what is happening in the image. Don't exceed 300 characters.
        Keywords: List {config['keyword_count']} relevant and descriptive keywords, separated by commas.

        Format your output exactly as follows:
        Headline: ...
        Description: ...
        Keywords: ...
        """


def parse_response(response):
    """Splits the model answer into headline, description and keywords. Missing fields stay "N/A" / empty."""
    fields = {}
    label = None  # label whose value is still expected on a following line
    for line in response.split('\n'):
        # Some models write "**Headline:**" and put the value on the next line
        match = re.match(r"[\s*#]*(Headline|Description|Keywords):[\s*]*(.*)", line)
        if match:
            label, value = match.groups()
        else:
            value = line
        value = value.strip().strip('*').strip()
        if label and value:
            fields[label] = value
            label = None
    headline = fields.get("Headline", "N/A")
    description = fields.get("Description", "N/A")
    keywords = extract_keywords("Keywords: " + fields["Keywords"]) if "Keywords" in fields else []

    # Remove quotation marks
    return headline.strip('"'), description.strip('"'), [x.strip('"') for x in keywords]


def process_image(image_path, config, results_file, report_only=False, json_output=False):
    """Processes a single image."""
    logging.info(f"--- Processing image: {os.path.basename(image_path)} ---")

    tone = config['tone'].split(',')
    model_name = config['model']
    temperature_setting = config['temperature']

    logging.info(f"Using tone: {tone[0]}, {tone[1]}")
    logging.info(f"Using Ollama model: {model_name}")
    logging.info(f"Using temperature setting: {temperature_setting}")

    headline = "N/A"
    description = "N/A"
    lstkeywords = []

    try:
        prompt_template = build_prompt(config)
        ollama_response = get_ollama_response(image_path, prompt_template, temperature_setting, model_name, config.get('thinking', THINKING),
                                              config.get('max_image_size', MAX_IMAGE_SIZE))

        if ollama_response:
            logging.info("Model raw response:\n---\n%s\n---", ollama_response)
            headline, description, lstkeywords = parse_response(ollama_response)

            logging.info(f"Generated Headline: \"{headline}\"")
            logging.info(f"Generated Description: \"{description}\"")
            logging.info(f"Generated Keywords: {lstkeywords}")

            if not report_only:
                # UTF-8 explicitly: Windows would otherwise use its local code page and break umlauts
                with ExifToolHelper(executable=config.get("exiftool_path"), encoding="utf-8") as et:
                    metadata = {
                        "IPTC:Headline": headline,
                        "XMP-dc:Title": headline,
                        "IPTC:Caption-Abstract": description,
                        "EXIF:UserComment": description,
                        "XMP-dc:Description": description,
                        "IPTC:Keywords": lstkeywords,
                        "XMP-dc:Subject": lstkeywords,
                    }
                    et.set_tags(image_path, metadata, params=["-charset", "filename=utf8", "-overwrite_original"])
                    logging.info(f"Successfully wrote metadata to: {os.path.basename(image_path)}")
            else:
                logging.info(f"Report-only mode: Skipped writing metadata to {os.path.basename(image_path)}")

            # Machine-readable output for external callers (e.g. a darktable Lua
            # script). This is opt-in via --json so plain standalone CLI usage
            # keeps behaving exactly as before. logging goes to stderr by
            # default, so stdout stays clean for this single JSON line.
            if json_output:
                print(json.dumps({
                    "path": image_path,
                    "headline": headline,
                    "description": description,
                    "keywords": lstkeywords,
                }), flush=True)
        else:
            logging.warning(f"No Ollama response for image: {os.path.basename(image_path)}")

    except Exception as e:
        logging.error(f"An unexpected error occurred while processing image {os.path.basename(image_path)}: {e}")
    finally:
        # Write results to the file
        results_file.write(f"Image Name: {os.path.basename(image_path)}\n")
        results_file.write(f"  Headline: {headline}\n")
        results_file.write(f"  Description: {description}\n")
        results_file.write(f"  Keywords: {', '.join(lstkeywords)}\n")
        results_file.write("-" * 50 + "\n")  # Separator for readability


def move_image(image_path, target_dir):
    """Moves an image into target_dir without overwriting; adds _01, _02, ... if the name is taken. Returns the new path."""
    if not os.path.isdir(target_dir):
        raise FileNotFoundError(f"Target folder does not exist: {target_dir}")
    stem, ext = os.path.splitext(os.path.basename(image_path))
    target = os.path.join(target_dir, stem + ext)
    number = 0
    while os.path.exists(target):
        if os.path.samefile(image_path, target):
            return target  # already there
        number += 1
        target = os.path.join(target_dir, f"{stem}_{number:02d}{ext}")
    shutil.move(image_path, target)
    return target


def handle_image(image_path, config, results_file, args):
    """Processes one image and moves it if requested, even when the model gave no answer."""
    process_image(image_path, config, results_file, args.report_only, args.json)
    if args.move_to:
        try:
            target = move_image(image_path, args.move_to)
            logging.info(f"Moved image to: {target}")
            if args.json:
                print(json.dumps({"moved_to": target}), flush=True)
        except OSError as e:
            logging.error(f"Could not move {image_path}: {e}")


def main():
    """Main function to process images."""
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    parser = argparse.ArgumentParser(description="Process images with Ollama and ExifTool.")
    parser.add_argument("path", help="Path to an image file or a directory containing images.")
    parser.add_argument("--report-only", action="store_true",
                         help="If set, images' metadata will not be modified. Only a report file will be generated.")
    parser.add_argument("--json", action="store_true",
                         help="Print one JSON object per line to stdout with path/headline/description/keywords. "
                              "Used for scripting, e.g. a darktable Lua export-storage integration.")
    parser.add_argument("--move-to", metavar="DIR",
                         help="Move each image into this existing folder afterwards, never overwriting files. "
                              "With --json, prints a second line with moved_to.")
    args = parser.parse_args()
    if args.move_to and args.report_only:
        parser.error("--move-to cannot be combined with --report-only")

    config = load_config()
    processed_image_count = 0

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    results_filename = f"metadata-run-{timestamp}.txt"
    results_file_path = os.path.join(RESULTS_DIR, results_filename)

    with open(results_file_path, "w", encoding="utf-8") as results_file:
        results_file.write(f"Metadata Processing Run - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        if args.report_only:
            results_file.write("--- REPORT ONLY MODE ---\n")
        results_file.write("=" * 60 + "\n\n")

        if os.path.isfile(args.path):
            if args.path.lower().endswith(('.jpg', '.jpeg')):
                handle_image(args.path, config, results_file, args)
                processed_image_count += 1
            else:
                logging.warning(f"Provided file '{args.path}' is not a JPEG image. Skipping.")
        elif os.path.isdir(args.path):
            logging.info(f"Processing all JPEG images in directory: {args.path}")
            for filename in os.listdir(args.path):
                if filename.lower().endswith(('.jpg', '.jpeg')):
                    image_path = os.path.join(args.path, filename)
                    handle_image(image_path, config, results_file, args)
                    processed_image_count += 1
                else:
                    logging.info(f"Skipping non-JPEG file: {filename}")
        else:
            logging.error(f"Invalid path provided: {args.path}. Please provide a valid file or directory path.")

    final_results_filename = f"metadata-run-{timestamp}-{processed_image_count}_images.txt"
    os.rename(results_file_path, os.path.join(RESULTS_DIR, final_results_filename))
    logging.info(f"Processing complete. Results saved to: {os.path.join(RESULTS_DIR, final_results_filename)}")


if __name__ == "__main__":
    main()
