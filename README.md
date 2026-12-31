# ReturnEase

*E-Commerce Return Risk and Policy Assistant*

ReturnEase helps a reviewer assess a return request, check relevant
eBay.com policy summaries and save a case for human review. This SWE402
project uses synthetic claims in USD. A model score cannot establish intent.
The app cannot issue refunds, send messages or change eBay orders.

## Project Files

| File or Directory | Description |
|---|---|
| `ReturnEase.ipynb` | Data preparation, exploratory data analysis and model development with saved outputs. |
| `frontend/` | Streamlit frontend source code. |
| `backend/` | FastAPI backend, trained model, RAG pipeline and Haystack agent. |
| `frontend/Dockerfile` | Dockerfile for building the frontend image. |
| `backend/Dockerfile` | Dockerfile for building the backend image. |
| `compose.yaml` | Docker Compose configuration for building and running the application from source. |
| `release/compose.yaml` | Docker Compose configuration for running the published Docker Hub images. |
| `release/DockerHub-links.txt` | Links to the frontend and backend Docker Hub repositories. |
| `.env.example` | Template for environment variables and API configuration. |
| `data/` | Dataset used for model development. |
| `results/` | Model evaluation and retrieval evaluation results. |
| `tests/` | Automated application tests. |

## Docker Hub Repositories

- [Frontend Image](https://hub.docker.com/r/aureliatjen/refunddesk-ui)
- [Backend Image](https://hub.docker.com/r/aureliatjen/refunddesk-api)

## Run the application

Docker runs the web application with its own Python environment and a
trained model. No local Python installation or training is required to
launch the website. To run the analysis separately, see
[Reproduce the analysis and checks](#reproduce-the-analysis-and-checks).

Start Docker Desktop with Linux containers and Docker Compose. Check that
ports 8000 and 8501 are available. Use **Option A** for the published
release or **Option B** to build from source.

### Option A · Run from published images

Use the release folder supplied with the Docker Hub links. Its
`compose.yaml` contains the image names. The file pulls both app images and
starts MongoDB and Chroma. Use this path once the two public images are
available.

1. Open a terminal in the release folder. Copy `.env.example` to `.env` if
   you do not already have one. On Windows, run the following command in
   Command Prompt.

   ```bat
   if not exist .env copy .env.example .env
   ```

2. For the full hosted demonstration, enter your own Gemini key in `.env` as
   described below.
3. Start the four services with one command.

```sh
docker compose up -d --pull always --wait
```

### Option B · Build from source

Open the project folder that contains `compose.yaml`, `backend/` and
`frontend/`. Copy `.env.example` to `.env` if needed and configure Gemini.
The first build requires internet access.

```sh
docker compose up -d --build --wait
```

On Windows, `START.cmd` also builds and starts the source version.

### Test the published images separately

Stop the current stack with `docker compose stop` from its own directory
before switching versions. Open the **release** folder and run the command
below to use a separate Compose project. The first run creates its own
volumes for MongoDB and Chroma.

```sh
docker compose -p refunddesk-review up -d --pull always --wait
```

Use `docker compose -p refunddesk-review ps` to inspect that stack and
`docker compose -p refunddesk-review stop` to stop it. The original
project retains its saved tickets.

### Gemini configuration

Edit the local `.env` file in the directory containing the Compose file you
are running.

| Variable                 | Purpose                                   |
| ------------------------ | ----------------------------------------- |
| `GOOGLE_API_KEY`         | Gemini key. Leave blank for local checks. |
| `GEMINI_MODEL`           | Default model is `gemini-3.1-flash-lite`. |
| `GEMINI_FALLBACK_MODELS` | Optional comma-separated backup models.   |
| `DOCKERHUB_USER`         | Image owner in `compose.hub.yaml`.        |

Choose a model your account can access. Leave the fallback list empty to use
only one model. The generated release file already specifies the Docker Hub
image owner.

After changing the environment, run `docker compose up -d --wait` again in
the same directory. Keep credentials out of source control, archives, Docker
images, logs and recordings. Hosted requests use API quota and may send
questions, retrieved passages, synthetic claim details and scores to Gemini.
Use synthetic examples only.

## Verify the service

- [ReturnEase](http://localhost:8501) opens the web interface.
- [Health check](http://localhost:8000/health) should show `mongo` as `ok`
  and `chroma_passages` as 23. The Gemini flag checks configuration only.
  Use a hosted policy question to verify access.
- [FastAPI documentation](http://localhost:8000/docs) lists endpoint schemas
  and supports interactive requests.

### Walk through a claim

1. In **Investigate**, enter the example below. Click **Analyze claim** to
   see the class scores and SHAP contributions. The bundled model gives
   Fraudulent Return the highest score for this synthetic example. The case
   requires human review.
2. Open **AI agent** and ask “Investigate the reported defect, check the
   applicable return policy and suggest a reply for human review.” Enable
   **Create a pending review ticket** and click **Run agent**.
3. Review **Recommended checks** and **Draft for review**. Expand
   **Policy sources** and **Agent steps** to inspect the evidence and
   actions. In **Case history**, search by full or partial ticket ID,
   open the case and set its status to **Awaiting evidence**. Filter by
   that status and download the PDF. The app does not send the draft.
4. In **Policy library**, enter “Can a buyer demand free extras that were
   never in the offer?” Use **Find passages** to inspect the matching
   summaries. In hosted mode, select **Ask Gemini** and check the answer
   against passage A4. In local mode, select **Local answer** to read an
   extract. Local mode uses rules for agent routing.

**Gemini configured** means the backend has configuration values.
**Gemini responded** means a hosted request succeeded in the current
session. **Request failed** indicates an unsuccessful request. The
last result does not guarantee that the next request will succeed.

The following JSON is the body of a sample `POST /predict` request. The full
sample response is in `results/example.json` in the source package.
`days_to_return` counts calendar days from the order date to the return
request. `previous_dispute_count` counts earlier disputes for the buyer.

```json
{
  "product_category": "Electronics",
  "return_reason": "Defective/Broken",
  "refund_amount_requested_usd": 348.27,
  "days_to_return": 4,
  "previous_dispute_count": 3,
  "photo_evidence_provided": 1,
  "discount_used": 0,
  "address_change_before_delivery": 0
}
```

## Components and endpoints

### Services

| Component          | Role                                                |
| ------------------ | --------------------------------------------------- |
| Streamlit frontend | Collects claims and shows results and case history. |
| FastAPI backend    | Validates inputs, scores claims and runs the agent. |
| Chroma             | Stores embeddings of the policy summaries.          |
| MongoDB            | Stores saved claims, responses and review status.   |

Retrieval combines MiniLM cosine similarity with TF-IDF text similarity.

### Haystack workflow

ReturnEase uses Haystack 2.31.1 inside FastAPI. The policy pipeline connects
MiniLM, Chroma and TF-IDF retrieval to an answer component that checks source IDs.
The agent uses a custom adapter for the Gemini JSON planner in `backend/agent.py`.
Haystack executes `predict_api`, `policy_search` and, with explicit permission,
`create_case`. See [the workflow](backend/haystack_workflow.py).
A score alone uses no LLM. Local mode routes tools with rules and returns extracts.

After starting the source build, run `python check_haystack.py` to check 28 local
questions without saving a case. Add `--live` for one Gemini investigation and
eight held-out policy questions. Live tests use API quota. Each run writes a
new CSV. Review its answers against the cited policies for accuracy and omissions.

### API reference

| Endpoint                          | Purpose                                |
| --------------------------------- | -------------------------------------- |
| `GET /meta`                       | View input categories and ranges.      |
| `POST /predict`                   | Get four scores and SHAP values.       |
| `POST /retrieve`                  | Find relevant policy passages.         |
| `POST /ask`                       | Answer a policy question.              |
| `POST /agent`                     | Investigate a claim or ask a question. |
| `GET /advisories`                 | List the 25 most recent tickets.       |
| `GET /case-search`                | Search all tickets by ID and status.   |
| `POST /case-status?ticket_id=...` | Update the ticket status.              |
| `GET /cases/{ticket_id}/report`   | Download a case PDF.                   |

For policy requests, supply a question and a mode of `auto`, `local` or
`hosted`. The agent also accepts a claim and a save flag. To save a ticket,
supply a claim and set `save` to `true`. The backend requires both
prediction and policy checks before saving.

The hosted planner selects tools within backend constraints. The backend
checks cited IDs against retrieved notes. Policy answers and claim
investigations use separate instructions. The policy filter can remove a
stray workflow suggestion. Staff guidance can fall back to a labelled local
evidence summary if the generated text fails checks. The backend prepares
customer drafts from review templates. Reviewers should verify every answer
against its sources.

## Reproduce the analysis and checks

### Review the saved results

Open `ReturnEase.ipynb` in a notebook viewer. The tables and figures are
already included. The notebook uses 60,000 synthetic orders and separates
customers across the training, validation and test sets.

- Sections 1 to 6 cover the data audit, feature selection and clustering.
- Section 7 compares classifiers and tunes model settings. Sections 7.1
  and 7.2 examine class weighting and the effect of omitting each input.
- Sections 8 and 8.1 evaluate the selected model and its dependence on
  return timing. On 12,000 test claims, XGBoost achieved 93.93% accuracy
  and 90.40% macro F1. Policy Abuser recall was 63.93%.
- Sections 9 and 10 cover model export and SHAP explanations.
- Sections 11 and 12 cover simulated agent checks and limitations.

### Rerun the notebook (optional)

Use a separate copy of the source project. Running the notebook replaces
the exported model, metadata and evaluation files. The release folder
contains only the files needed to start the containers and the image links.

Activate a local Python virtual environment and run the following commands
from the source directory containing `data/`, `analysis/` and `backend/`.

```sh
python -m pip install -r requirements-dev.txt
python -m jupyter lab ReturnEase.ipynb
```

Select the kernel for that environment and run the cells in order. Docker
supplies Python separately for the web application.

To use a newly exported model in the source deployment, rebuild the
backend with `docker compose up -d --build --wait backend`.

### Run application checks

On Windows, `CHECK-LOCAL.cmd` runs local checks against the running
source stack, saves a synthetic review ticket and writes evaluation files.
For individual checks, use the development environment above.

- Run `python -m unittest discover -s tests -v` to check backend controls
  with mocked provider responses.
- With the stack running, `python test_api.py` exercises local API routes.
  Use a separate working copy to preserve earlier evidence files.
- `python check_policy_v2.py --live` checks one earlier failure and four
  follow-up questions. It consumes Gemini quota for missing rows and resumes
  from the saved CSV. Keep the original eight-question evaluation separate.
  Citation matches alone cannot establish answer quality. Review each
  response against the cited text.

## Troubleshooting and shutdown

Run `docker compose ps -a` and `docker compose logs --tail=40 backend` in
the active Compose folder. If the API is still starting, wait for a healthy
backend before testing. If a hosted request times out, verify model access
and service availability before retrying. A failed hosted call can still
consume quota.

Use `docker compose stop` to stop services and `docker compose start` to
resume them. Named volumes retain ticket records and the vector collection.
Avoid removing volumes when preserving evidence.

## Data and attribution

The [synthetic return dataset][dataset] by sarveshchhetri contains 60,000
simulated records. The labels describe patterns in this dataset. Performance
on real transactions or other markets remains unverified.

The 23 English summaries in `backend/knowledge/` draw on four eBay.com
sources.

- [Money Back Guarantee][guarantee]
- [Seller return guide][returns]
- [Abusive buyer policy][conduct]
- [Seller protections][protections]

Check the original terms for any real case. This is an independent academic
project.

The encoder uses [Xenova all-MiniLM-L6-v2][encoder]. See
`LICENSE-THIRD-PARTY.txt` for the Apache 2.0 text and the font notices
bundled with the project.

[dataset]:
  https://huggingface.co/datasets/sarveshchhetri/E-commerce_return_abuse_detection_dataset

[guarantee]:
  https://www.ebay.com/help/policies/ebay/ebay?id=4210

[returns]:
  https://www.ebay.com/help/selling/getting-paid/returns-refunds-buyers?id=4115

[conduct]:
  https://www.ebay.com/help/policies/rules-policies-buyers/abusive-buyer-policy?id=4374

[protections]:
  https://www.ebay.com/help/policies/rules-policies-for-buyers/buyer-protection-program?id=4345

[encoder]:
  https://huggingface.co/Xenova/all-MiniLM-L6-v2
