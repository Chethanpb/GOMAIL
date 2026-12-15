# GoMail · From a message to a prediction

GoMail uses supervised learning. Each training example has text and a known category. The model learns patterns from examples and uses those patterns to label new messages.

## Give a two-minute demo

The trained model ships with GoMail. After installing dependencies and running migrations as described in the [README](README.md#local-setup), start Django in PowerShell.

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Open [GoMail](http://127.0.0.1:8000/), create a local account and send these messages to your own GoMail address. The results below were observed with the saved pipeline.

| Subject | Body | Prediction |
| --- | --- | --- |
| Team meeting tomorrow at 10 | Please review the agenda | Primary |
| Exclusive summer sale | Enjoy 50% off your next purchase shop now | Promotions |
| Congratulations | You won a free cash prize click here to claim now | Spam |

Open the received copy. Choose **Review category**. For the second example, the model picked up “exclusive”, “exclusive summer”, “enjoy” and “summer”. Show how the Promotions filter finds the message. Change its category to Primary and check the Primary filter. The original prediction stays visible. The correction affects only your copy and does not retrain the model.

Try a failure case in a second terminal.

```powershell
.\.venv\Scripts\python.exe -m mail.ml.predict "50% off today only"
```

The model chose Spam. A short offer from a store you subscribed to could be Promotions. Text alone does not tell the model whether you signed up. This is why GoMail keeps all three categories visible in the Inbox.

## How training works

### 1. Collect examples and define the labels

[The data loader](mail/ml/data.py) downloads two public sources on first use, verifies the SHA-256 checksums and caches them under `ml_data/`. It reads email archives in memory, skips attachments and uses the subject and message text. GoMail accounts and private inboxes are outside the training data.

| Source | Mapping used here |
| --- | --- |
| [Apache SpamAssassin public corpus](https://spamassassin.apache.org/old/publiccorpus/) | Spam and spam_2 become Spam. Easy ham and hard ham become Primary. |
| [imnim multiclass email dataset](https://huggingface.co/datasets/imnim/multiclass-email-classification) | Any Promotions or Newsletters tag becomes Promotions. Other messages become Primary. |

These are project-specific mapping choices. Legitimate mail can include offers. A newsletter may be informational. All Promotions examples come from one source and all Spam examples come from the other. Differences in writing style, age and formatting can make the task easier than classifying fresh mail. The imnim dataset includes many repeated patterns. Evaluate on a separate, recently labeled inbox before considering automatic filtering.

### 2. Clean and split the data

[Shared preprocessing](mail/ml/text.py) combines the subject with up to 12,000 body characters, lowercases text and replaces links, email addresses and numbers with common tokens. It removes punctuation. For example, “Save 50% TODAY!” becomes “save number today”.

The loader discards empty text, merges exact normalized duplicates and removes conflicting duplicates. That leaves **6,561 messages**. Messages with the same normalized subject stay together, including common reply and forward prefixes. Messages with no usable subject use their text as the group. Similar templates with different subjects can still cross splits.

[Training](mail/ml/train.py) holds out 1,313 messages for the final test. The remaining 5,248 are used to choose a model. With four-fold cross-validation, each model trains on three parts and validates on the fourth, rotating until each part has served as validation once. The split balances the labels as closely as the groups allow. Seed 42 makes the split repeatable.

### 3. Turn words into numbers with TF-IDF

TF stands for term frequency. A repeated term gets more weight, with diminishing returns. IDF stands for inverse document frequency. A term that appears in nearly every email has less power to distinguish one email from another.

For example, “exclusive summer” can help identify a sale more than “the”. The vectorizer learns individual words and adjacent word pairs. It drops terms found in fewer than two training documents or more than 98% of them and keeps up to 45,000 features. Most entries for one message are zero, so scikit-learn stores only the nonzero entries.

The scikit-learn Pipeline fits a fresh vectorizer inside each training fold. Validation and test messages use the vocabulary and weights learned from training. This prevents their word frequencies from leaking into training.

### 4. Compare algorithms fairly

| Method | How it makes a decision | Mean validation macro F1 |
| --- | --- | ---: |
| Majority baseline | Always guesses the largest category | 27.12% |
| Logistic regression | Learns a weight per feature and estimates class probabilities | 90.40% |
| Complement Naive Bayes | Learns which words occur outside each class | 91.20% |
| Linear SVM | Learns boundaries that separate the classes with a wide margin | **92.24%** |

Primary has 3,598 development messages and Promotions has only 248. Macro F1 gives each category an equal vote. The linear SVM and logistic regression also use balanced class weights to penalize mistakes on smaller classes more heavily.

The linear SVM had the highest average validation score. Its scores ranged from 89.06% to 94.32% across folds. The comparison supports choosing it for this dataset. The difference from Naive Bayes is small enough that a new dataset could change the ranking.

### 5. Evaluate the winner on unseen messages

The winning pipeline was refitted on all 5,248 development messages and evaluated on the reserved test set. The saved model is that evaluated pipeline.

![Model comparison and confusion matrix](ml_results.svg)

| Category | Precision | Recall | F1 | Test examples |
| --- | ---: | ---: | ---: | ---: |
| Primary | 98.00% | 98.00% | 98.00% | 900 |
| Promotions | 87.27% | 77.42% | 82.05% | 62 |
| Spam | 96.93% | 98.86% | 97.88% | 351 |

- **Accuracy** measures all correct guesses. 1,277 out of 1,313 were correct, or 97.26%.
- **Spam precision** asks how many messages marked Spam really were spam. It was 347 of 358. Eleven Primary messages were incorrectly flagged.
- **Spam recall** asks how much actual spam was caught. It was 347 of 351. Four slipped through as Primary.
- **F1** balances precision and recall using their harmonic mean. Averaging the three class F1 scores gives **92.65% macro F1**.
- **Error analysis** shows 14 Promotions messages were labeled Primary. The test set has just 62 Promotions examples. More diverse, human-labeled offers and newsletters are a priority for the next evaluation.

See [the complete metrics](ml_results.json) for individual fold scores and the confusion matrix.

### 6. Use the model inside Django

[Delivery](mail/services/delivery.py) calls [the predictor](mail/ml/predict.py) once per message. A cached Joblib pipeline transforms the subject and body and scores all three classes. The highest score wins. SVM scores are margins, so GoMail does not display them as confidence percentages.

For each present term, the explanation multiplies its TF-IDF value by the difference between the winner's weight and the runner-up's weight. Up to four positive contributions are displayed. These are clues about the decision. The final score also includes the intercept and other terms.

Each recipient has an independent category, original prediction and explanation. The Sent copy stays unchanged. Earlier mail is not retroactively classified. If the model is missing, unreadable or recognizes no terms, mail still arrives without a prediction. GoMail delivers between accounts on the same installation.

## Optional retraining

Follow the [README](README.md) for a new checkout. In an existing virtual environment use these commands from the repository root.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m mail.ml.train
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe -m mail.ml.predict "Exclusive summer sale" "Enjoy 50% off your next purchase shop now"
```

Training replaces `ml_artifacts/classifier.joblib`, `ml_results.json` and `ml_results.svg`. Restart Django after retraining to reload the cached model. Only load trusted Joblib files. The raw datasets stay local and require internet access on the first training run. For a different dataset, review the labels and checksums and reserve a fresh test set before tuning.

## A short interview explanation

“I built a three-class email classifier in Django. I cleaned and deduplicated public emails, grouped repeated subjects and kept a separate test set. I put TF-IDF inside a scikit-learn pipeline so each validation fold learned its own vocabulary. I compared three algorithms using macro F1 because Promotions was rare. The linear SVM won and reached 92.65% macro F1 on held-out data. I added explanations and private corrections because the model still misclassified some legitimate mail. My next evaluation would use recent messages from a separate source.”
