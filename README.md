# Model Desk AI

Standalone chat with model switching, local chat history, search, rename, Markdown downloads and code copying. Adapted from the Model Desk workspace in yongsian05-crypto/Project1.

## Render

Create a Blueprint from render.yaml and enter OPENROUTER_API_KEY in Render. A new service does not inherit secrets or browser history from another origin. The chat page uses the same origin as the Flask API.

## Local development

Install dependencies with `pip install -r requirements.txt`, set OPENROUTER_API_KEY in your environment and run `flask --app server run`. Open http://localhost:5000.

Chat history is stored locally in this browser. Messages and context are sent to the selected model through the server. Stop cancels the browser request. Upstream generation can continue. Restrict access and set provider usage limits before sharing a deployment. The app has no built-in authentication.
