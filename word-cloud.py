import sqlite3
from collections import Counter
from wordcloud import WordCloud, STOPWORDS
import matplotlib.pyplot as plt
from datetime import datetime
import spacy
import nltk
from nltk.corpus import words

# Download the dictionary corpus (only needs to run once)
try:
    nltk.data.find('corpora/words')
except LookupError:
    nltk.download('words')

# Create a global set of valid English words in lowercase
VALID_ENGLISH_WORDS = set(word.lower() for word in words.words())

# 1. Global Initialization
# Disable lemmatizer in addition to parser/ner to maximize throughput
nlp = spacy.load("en_core_web_sm", disable=["parser", "ner", "lemmatizer"])

# Unify WordCloud STOPWORDS with custom exclusions into a single global set
CUSTOM_EXCLUSIONS = set(STOPWORDS).union({
    "subject", "just", "message", "sent", "original", "brill", "robert",
    "yahoo", "mailto", "operations", "manager", "one", "internet", 
    "onscreen", "don", "movies", "guide", "mail", "tribune", "time",
    "gonzalez", "john", "mary", "andre", "gilbert", "david", "alex"
})

def extract_corpus(db_path, table_name="communications"):
    """
    Executes a single database read operation, extracting all valid 
    text into RAM and converting it to lowercase.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(f"SELECT body FROM {table_name} WHERE body IS NOT NULL")
    data = [row[0].lower() for row in cursor.fetchall()]
    conn.close()
    return data

def process_corpus_frequencies(data):
    """
    Processes the text corpus through a multi-core NLP pipeline once.
    Simultaneously routes tokens to aggregate, noun, and verb counters.
    """
    all_counts = Counter()
    noun_counts = Counter()
    verb_counts = Counter()
    
    # Stream data through nlp.pipe utilizing all CPU cores
    all_counts = Counter()
    noun_counts = Counter()
    verb_counts = Counter()
    
    for doc in nlp.pipe(data, n_process=-1, batch_size=1000):
        for token in doc:
            # Universal Filtering Criteria Updated with Dictionary Check
            if (token.is_alpha and 
                len(token.text) >= 3 and 
                not token.is_stop and 
                token.text not in CUSTOM_EXCLUSIONS and
                token.text in VALID_ENGLISH_WORDS): # <--- DICTIONARY VALIDATION
                
                word = token.text
                all_counts.update([word])
                
                if token.pos_ == "NOUN":
                    noun_counts.update([word])
                elif token.pos_ == "VERB":
                    verb_counts.update([word])
                    
    return all_counts, noun_counts, verb_counts


def render_visualization(frequencies, output_filename="aggregate_cloud.png"):
    """
    Renders the spatial map using the aggregated frequencies.
    """
    if not frequencies:
        print(f"Error: No valid text data extracted for {output_filename}.")
        return

    wordcloud = WordCloud(
        width=1920,
        height=1080,
        background_color='black',
        max_words=500,
        colormap='Pastel1'
    )
    
    wordcloud.generate_from_frequencies(frequencies)

    plt.figure(figsize=(16, 9))
    plt.imshow(wordcloud, interpolation='bilinear')
    plt.axis('off')
    
    plt.savefig(output_filename, format='png', dpi=300)
    plt.close()

if __name__ == "__main__":
    database_file = r"E:\Archive_Project\Databases\archive.db"
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_filename = f"cloud_{timestamp}-500.png"
    sub_directory = "Word_Clouds/"

    # 1. Single database extraction
    print("Extracting corpus from database...")
    corpus_data = extract_corpus(database_file)
    
    # 2. Single multi-core NLP pass calculating all three datasets simultaneously
    print("Processing corpus through NLP pipeline (this may take a moment)...")
    aggregate_freq, noun_freq, verb_freq = process_corpus_frequencies(corpus_data)
    
    # 3. Render and save all three visualizations
    print("Rendering visualizations...")
    render_visualization(aggregate_freq, output_filename=sub_directory + "aggregate_" + unique_filename)
    render_visualization(noun_freq, output_filename=sub_directory + "noun_" + unique_filename)
    render_visualization(verb_freq, output_filename=sub_directory + "verb_" + unique_filename)
    
    print("Process complete.")