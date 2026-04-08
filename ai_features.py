from transformers import pipeline, BartForConditionalGeneration, BartTokenizer
import torch

# Load models once
print("Loading AI models...")

# Sentiment analysis (small & fast)
sentiment_analyzer = pipeline(
    "sentiment-analysis",
    model="distilbert-base-uncased-finetuned-sst-2-english"
)

# Text generation
text_generator = pipeline(
    "text-generation",
    model="gpt2",
    max_length=200
)

# Summarization
summarizer_tokenizer = BartTokenizer.from_pretrained("facebook/bart-large-cnn")
summarizer_model = BartForConditionalGeneration.from_pretrained("facebook/bart-large-cnn")

print("AI models loaded!")

def generate_text(prompt, max_length=200):
    """Generate text from prompt"""
    try:
        result = text_generator(
            prompt,
            max_length=max_length,
            num_return_sequences=1,
            temperature=0.7,
            do_sample=True,
            pad_token_id=50256
        )
        generated = result[0]['generated_text']
        return generated, None
    except Exception as e:
        return None, str(e)

def summarize_text(text, max_length=150, min_length=40):
    """Summarize long text"""
    try:
        if len(text.split()) < 30:
            return None, "Text too short to summarize (need 30+ words)"

        inputs = summarizer_tokenizer(
            text,
            return_tensors="pt",
            max_length=1024,
            truncation=True
        )

        summary_ids = summarizer_model.generate(
            inputs["input_ids"],
            max_length=max_length,
            min_length=min_length,
            length_penalty=2.0,
            num_beams=4,
            early_stopping=True
        )

        summary = summarizer_tokenizer.decode(
            summary_ids[0],
            skip_special_tokens=True
        )
        return summary, None
    except Exception as e:
        return None, str(e)

def analyze_sentiment(text):
    """Analyze sentiment of text"""
    try:
        result = sentiment_analyzer(text[:512])[0]
        label = result['label']
        score = round(result['score'] * 100, 1)

        if label == 'POSITIVE':
            emoji = '😊'
            color = 'green'
        else:
            emoji = '😔'
            color = 'red'

        return {
            'label': label,
            'score': score,
            'emoji': emoji,
            'color': color
        }, None
    except Exception as e:
        return None, str(e)

def check_grammar(text):
    """Basic grammar check"""
    issues = []

    # Check for double spaces
    if '  ' in text:
        issues.append("Double spaces found")

    # Check for missing capital at start
    if text and not text[0].isupper():
        issues.append("Sentence should start with capital letter")

    # Check for common mistakes
    common_mistakes = {
        'i ': 'I ',
        'dont': "don't",
        'cant': "can't",
        'wont': "won't",
        'its a': "it's a",
    }

    suggestions = []
    text_lower = text.lower()
    for mistake, correction in common_mistakes.items():
        if mistake in text_lower:
            suggestions.append(f'Consider: "{mistake}" → "{correction}"')

    return {
        'issues': issues,
        'suggestions': suggestions,
        'score': max(0, 100 - len(issues) * 10 - len(suggestions) * 5)
    }, None