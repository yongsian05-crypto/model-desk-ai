# Model Desk AI • Studio

Replace the files at the root of your Model Desk AI repository with the contents of this ZIP. Keep the names unchanged. The browser must load the page from Flask, not by opening index.html locally.

## Existing Render web service

Use the repository root. Build with `pip install -r requirements.txt` and start with `gunicorn --timeout 150 server:app`. The health path is /health. For an existing service, update Environment and deploy the latest commit. Editing render.yaml alone might not change an existing manually configured service.

Use OpenRouter keys only. Set the following environment variables in Render. Keep values out of GitHub, the web page and exported chats.

| Variable | When used |
| --- | --- |
| OPENROUTER_CHAT_KEY | Text, source files, DOCX and PDF text |
| OPENROUTER_VISION_KEY | Photos, sampled video frames and mixed requests containing images |
| OPENROUTER_API_KEY | Fallback for either missing key, compatible with the previous release |

For one key, set only the fallback. For strict separation, set both dedicated keys and leave the fallback empty. Leave unused values blank if prompted during Blueprint creation. Changing models does not change which key handles a request. Keys are selected by attachment type.

## Use

Choose the chat and vision defaults in Models & settings. The top selector switches to vision when attaching a picture or video. The model catalog refreshes from OpenRouter and lists free models. Auto may choose different models for different requests. Availability and rate limits vary.

Attach up to four files per message. Drag and drop or paste images. JPEG, PNG and WebP images up to 12 MB are converted to JPEG up to 1600 px. Browser-decodable MP4, WebM and MOV clips up to 60 MB are sampled locally at six points, 960 px maximum. No audio or full video is sent. Brief events can be missed. Maximum twelve frames/images and 16 MB total after conversion.

Text PDFs up to 30 pages, DOCX, TXT, Markdown, CSV, JSON and supported code files are limited to 5 MB each and 60,000 combined characters including your prompt. DOCX uses body text only. For scans attach page images. Smaller models may accept less.

Files are processed for that turn only. Reattach for follow-up analysis. History in this browser includes filenames, prompts and responses. The app sends up to 20 prior text messages with the next request. Stop interrupts the local request but upstream generation may continue.

## Before sharing

The app does not include account login. Anyone with access can send requests against the configured accounts. Restrict service access and configure usage limits before public deployment. Avoid confidential uploads. Requests go to OpenRouter and the selected provider.

## Local checks

Use Python 3.11 or later, install requirements, set environment variables, then run `flask --app server run`. Try a regular question, attach a text file, then add an image and confirm the model selector changes. For video use a short H.264 MP4.
