import re
import time
import joblib
import pandas as pd
from datasets import load_dataset
import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

try:
    lemmatizer = WordNetLemmatizer()
    stop_words = set(stopwords.words('english'))
except Exception:
    nltk.download('stopwords', quiet=True)
    nltk.download('wordnet', quiet=True)
    nltk.download('omw-1.4', quiet=True)
    lemmatizer = WordNetLemmatizer()
    stop_words = set(stopwords.words('english'))

def preprocess_text(text):
    """
    NLP Text Preprocessing Pipeline:
    1. Strip HTML tags (e.g. <br /> tags in IMDb reviews)
    2. Lowercase and strip punctuation/numbers
    3. Tokenize, remove stopwords, and lemmatize
    """
    text = re.sub(r'<.*?>', ' ', str(text))
    text = re.sub(r'[^a-zA-Z\s]', '', text.lower())
    tokens = text.split()
    cleaned = [lemmatizer.lemmatize(word) for word in tokens if word not in stop_words and len(word) > 2]
    return ' '.join(cleaned)

def train_sentiment_model(sample_size=20000):
    print("=" * 60)
    print("       CineMatch NLP & Sentiment Analysis Pipeline")
    print("=" * 60)
    
    start_time = time.time()
    
    # 1. Load Dataset
    print("\n[1/6] Loading IMDb 50K Movie Reviews Dataset...")
    dataset = load_dataset("stanfordnlp/imdb")
    df_train = pd.DataFrame(dataset['train'])
    df_test = pd.DataFrame(dataset['test'])
    df_all = pd.concat([df_train, df_test], ignore_index=True)
    
    if sample_size and sample_size < len(df_all):
        print(f"      Sampling {sample_size} balanced reviews for training...")
        df_sample = df_all.sample(n=sample_size, random_state=42).reset_index(drop=True)
    else:
        df_sample = df_all.reset_index(drop=True)
        
    print(f"      Total reviews in training pool: {len(df_sample)}")

    # 2. NLP Text Preprocessing
    print("\n[2/6] Running NLP Preprocessing (cleaning HTML, stopwords, lemmatization)...")
    t0 = time.time()
    df_sample['cleaned_text'] = df_sample['text'].apply(preprocess_text)
    print(f"      Preprocessing finished in {time.time() - t0:.1f}s")

    X = df_sample['cleaned_text']
    y = df_sample['label']

    # 3. Train/Test Split (80% Train, 20% Test)
    print("\n[3/6] Splitting data into 80% Train and 20% Test sets...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"      Train samples: {len(X_train)}, Test samples: {len(X_test)}")

    # 4. TF-IDF Feature Extraction
    print("\n[4/6] Extracting TF-IDF Features (top 25,000 unigrams & bigrams)...")
    vectorizer = TfidfVectorizer(
        max_features=25000,
        ngram_range=(1, 2),
        sublinear_tf=True
    )
    X_train_vec = vectorizer.fit_transform(X_train)
    X_test_vec = vectorizer.transform(X_test)
    print(f"      Vocabulary matrix shape: {X_train_vec.shape}")

    # 5. Train Classifier
    print("\n[5/6] Training Logistic Regression Classifier...")
    model = LogisticRegression(C=1.5, max_iter=1000, random_state=42)
    model.fit(X_train_vec, y_train)
    print("      Model training complete!")

    # 6. Evaluation
    print("\n[6/6] Evaluating on Unseen Test Set...")
    y_pred = model.predict(X_test_vec)
    acc = accuracy_score(y_test, y_pred)
    print(f"\n============================================================")
    print(f"   Model Accuracy: {acc * 100:.2f}%")
    print(f"============================================================")
    print("\nClassification Report:\n")
    print(classification_report(y_test, y_pred, target_names=['Negative (0)', 'Positive (1)']))

    # Save trained artifacts
    joblib.dump(vectorizer, 'tfidf_vectorizer.pkl')
    joblib.dump(model, 'sentiment_model.pkl')
    print("[+] Exported 'tfidf_vectorizer.pkl'")
    print("[+] Exported 'sentiment_model.pkl'")
    
    elapsed = time.time() - start_time
    print(f"\nPipeline successfully completed in {elapsed:.1f} seconds!")
    print("The NLP sentiment engine is ready for CineMatch!")

if __name__ == "__main__":
    import os
    env_sample = os.environ.get("TRAIN_SAMPLE_SIZE")
    train_sentiment_model(sample_size=int(env_sample) if env_sample else None)
