import gradio as gr
import os
from google.cloud import storage
import requests
import json
from google.cloud import logging as cloud_logging
import pandas as pd
def list_gcs_files(bucket_name, prefix):
    try:
        storage_client = storage.Client()
        bucket = storage_client.bucket(bucket_name)
        blobs = bucket.list_blobs(prefix=prefix)
        return [blob.name for blob in blobs]
    except Exception as e:
        return [str(e)]

# Function to show content of a selected local file
def show_local_file_content(file):
    if file is None:
        return None, None, None, None

    content = ""
    image = None
    video = None
    audio = None

    file_path = file.name
    file_extension = os.path.splitext(file_path)[1].lower()

    if file_extension in ['.txt', '.py', '.json', '.md']:
        with open(file_path, 'r') as f:
            content = f.read()
    elif file_extension in ['.jpg', '.jpeg', '.png', '.gif']:
        image = file_path
    elif file_extension in ['.mp4', '.avi', '.mov']:
        video = file_path
    elif file_extension in ['.mp3', '.wav', '.ogg']:
        audio = file_path

    return content, image, video, audio

# Function to show content of a selected GCS file
def show_gcs_file_content(gcs_file_path, bucket_name):
    content = ""
    image = None
    video = None
    audio = None

    if gcs_file_path and bucket_name:
        try:
            storage_client = storage.Client()
            bucket = storage_client.bucket(bucket_name)
            blob = bucket.blob(gcs_file_path)
            file_extension = os.path.splitext(gcs_file_path)[1].lower()

            if not os.path.exists("temp"):
                os.makedirs("temp")

            temp_file_path = os.path.join("temp", os.path.basename(gcs_file_path))
            blob.download_to_filename(temp_file_path)

            if file_extension in ['.txt', '.py', '.json', '.md']:
                with open(temp_file_path, 'r') as f:
                    content = f.read()
            elif file_extension in ['.jpg', '.jpeg', '.png', '.gif']:
                image = temp_file_path
            elif file_extension in ['.mp4', '.avi', '.mov']:
                video = temp_file_path
            elif file_extension in ['.mp3', '.wav', '.ogg']:
                audio = temp_file_path
        except Exception as e:
            content = str(e)

    return content, image, video, audio


def make_api_request(method, url, headers, body):
    try:
        headers_dict = json.loads(headers) if headers else {}
        response = requests.request(
            method,
            url,
            headers=headers_dict,
            data=body,
            timeout=30
        )
        return response.json()
    except Exception as e:
        return {"error": str(e)}

def fetch_logs(log_name):
    try:
        logging_client = cloud_logging.Client()
        logger = logging_client.logger(log_name)
        entries = logger.list_entries()

        log_data = []
        for entry in entries:
            log_data.append({
                "timestamp": entry.timestamp,
                "severity": entry.severity,
                "payload": str(entry.payload)
            })

        return pd.DataFrame(log_data)
    except Exception as e:
        return pd.DataFrame([{"error": str(e)}])


with gr.Blocks() as demo:
    gr.Markdown("# Gradio Dashboard")
    with gr.Tab("File Explorer"):
        with gr.Row():
            with gr.Column(scale=1):
                gr.Markdown("### Local File Explorer")
                file_explorer = gr.FileExplorer(label="Local Files")

                gr.Markdown("### GCS File Explorer")
                gcs_bucket_name = gr.Textbox(label="GCS Bucket Name")
                gcs_prefix = gr.Textbox(label="GCS Prefix (Optional)")
                list_gcs_button = gr.Button("List GCS Files")
                gcs_file_dropdown = gr.Dropdown(label="GCS Files")

            with gr.Column(scale=2):
                text_viewer = gr.Textbox(label="Text Content", interactive=False, lines=20)
                image_viewer = gr.Image(label="Image Content")
                video_viewer = gr.Video(label="Video Content")
                audio_viewer = gr.Audio(label="Audio Content")

        file_explorer.change(fn=show_local_file_content, inputs=[file_explorer], outputs=[text_viewer, image_viewer, video_viewer, audio_viewer])

        list_gcs_button.click(
            fn=list_gcs_files,
            inputs=[gcs_bucket_name, gcs_prefix],
            outputs=[gcs_file_dropdown]
        )

        gcs_file_dropdown.change(
            fn=show_gcs_file_content,
            inputs=[gcs_file_dropdown, gcs_bucket_name],
            outputs=[text_viewer, image_viewer, video_viewer, audio_viewer]
        )
    with gr.Tab("API Tester"):
        gr.Markdown("### API Request")
        with gr.Row():
            api_method = gr.Dropdown(["GET", "POST", "PUT", "DELETE"], label="Method")
            api_url = gr.Textbox(label="URL")
        api_headers = gr.Textbox(label="Headers (JSON)", lines=3)
        api_body = gr.Textbox(label="Body (JSON)", lines=5)
        send_api_request_button = gr.Button("Send Request")

        gr.Markdown("### API Response")
        api_response = gr.JSON(label="Response")

        send_api_request_button.click(
            fn=make_api_request,
            inputs=[api_method, api_url, api_headers, api_body],
            outputs=[api_response]
        )
    with gr.Tab("Log Viewer"):
        gr.Markdown("### Cloud Logging Viewer")
        log_name_input = gr.Textbox(label="Log Name")
        fetch_logs_button = gr.Button("Fetch Logs")
        log_viewer_output = gr.DataFrame(label="Logs")

        fetch_logs_button.click(
            fn=fetch_logs,
            inputs=[log_name_input],
            outputs=[log_viewer_output]
        )
demo.launch()
