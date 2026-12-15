# GoMail

GoMail is a Django webmail application for users on the same server. It supports drafts, attachments, threaded replies, search, labels and bulk actions. Addresses default to `username@gomail.test`. Delivery is internal. The app does not connect to external mail providers.

## Project structure

| Module | Responsibility |
| --- | --- |
| [config](config/) | Django settings, database configuration and URL routing |
| [accounts](accounts/) | Registration, authentication, profiles and signatures |
| [mail/models.py](mail/models.py) | Shared messages and attachments, plus each user's mailbox state, labels and categories |
| [mail/views](mail/views/) | Compose, autosave, send, mailbox and download requests |
| [mail/services/compose.py](mail/services/compose.py) | Draft versions, replies and forwarding |
| [mail/services/recipients.py](mail/services/recipients.py) | Address validation and duplicate removal across To, Cc and Bcc |
| [mail/services/delivery.py](mail/services/delivery.py) | Classifies each message once and saves the sender and recipient copies in one transaction |
| [mail/services/attachments.py](mail/services/attachments.py) | File access and upload limits of five files and 10 MB per message |
| [mail/services/actions.py](mail/services/actions.py) | Folder changes, stars, labels, category corrections and deletion |
| [mail/queries.py](mail/queries.py) | Inbox filters, search and conversations scoped to the signed-in user |
| [templates](templates/) and [static](static/) | Django templates, responsive layouts, draft autosave and keyboard shortcuts |

## Email classification

GoMail assigns each incoming message to Primary, Promotions or Spam. All three remain visible in the Inbox. **Review category** shows the terms that influenced the prediction. A correction changes only the recipient's copy and leaves the original prediction available for comparison.

- [data.py](mail/ml/data.py) verifies and reads the [SpamAssassin](https://spamassassin.apache.org/old/publiccorpus/) and [imnim](https://huggingface.co/datasets/imnim/multiclass-email-classification) datasets. It removes duplicates and groups messages by normalized subject to keep related examples together.
- [text.py](mail/ml/text.py) normalizes subjects and bodies, including addresses, links and numbers.
- [train.py](mail/ml/train.py) fits TF-IDF on words and adjacent word pairs inside each training fold. It compares Complement Naive Bayes, logistic regression and a linear SVM using four-fold cross-validation. The linear SVM achieved the highest mean macro F1 at 92.24%.
- [predict.py](mail/ml/predict.py) loads the saved scikit-learn pipeline, predicts a category and ranks terms by their contribution to the winning score over the next closest class. Delivery still works if the model is unavailable.
- [chart.py](mail/ml/chart.py) generates the [model comparison and confusion matrix](ml_results.svg) from the [evaluation results](ml_results.json).

### Test results

The dataset contained 6,561 messages. Model selection used 5,248 messages. The selected linear SVM classified 1,277 of the 1,313 held-out messages correctly, giving **97.26% accuracy**.

| Category | Precision | Recall | F1 | Messages |
| --- | ---: | ---: | ---: | ---: |
| Primary | 98.00% | 98.00% | 98.00% | 900 |
| Promotions | 87.27% | 77.42% | 82.05% | 62 |
| Spam | 96.93% | 98.86% | 97.88% | 351 |
| Macro average | 94.07% | 91.43% | 92.65% | |

Promotions and Spam each came from a single source. The model may pick up differences between datasets, so these scores may differ on new mail. The [ML guide](ML_GUIDE.md) covers label mapping, evaluation and example predictions.

## Local setup

The repository includes the [trained TF-IDF and linear SVM pipeline](ml_artifacts/classifier.joblib). GoMail loads it on first use without downloading datasets or running training.

Use Python 3.12 or later. SQLite is the default database. From the repository root, run the following in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

On Linux or macOS, use `python3 -m venv .venv` and `source .venv/bin/activate` for the first two steps.

Open [GoMail](http://127.0.0.1:8000/) and create an account. In debug mode, run `python manage.py sample_inbox USERNAME` to add 12 fictional messages to an existing account. For an empty database, `python manage.py seed_demo` creates demo accounts and prints the login details.

Optional retraining with `python -m mail.ml.train` downloads the datasets and replaces the local pipeline and evaluation reports. Restart Django to load the new model.

## Tests

Run `python manage.py test` for account, mail and classification tests, including predictions from the bundled pipeline.

```sh
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python manage.py test browser_checks
```
