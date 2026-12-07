"""Build original, curated English-learning dialogue examples for RUS.

All lesson text in this file is authored for this project. It is not scraped
from dictionaries, books, podcasts, or third-party datasets.
"""
import argparse
import csv
from pathlib import Path

END = "<|end_of_turn|>"

LESSONS = [
    ("What is a noun?", "A noun names a person, place, thing, or idea. Examples include teacher, city, pencil, and freedom."),
    ("What is a verb?", "A verb expresses an action or a state. In 'The dog runs,' runs is the action. In 'She is calm,' is links the subject to a state."),
    ("What is an adjective?", "An adjective describes a noun. In 'the bright light,' bright describes the light."),
    ("What is an adverb?", "An adverb can describe a verb, an adjective, or another adverb. In 'She spoke softly,' softly explains how she spoke."),
    ("What is a pronoun?", "A pronoun can replace a noun. For example, 'Maya has a book. She reads it.' She replaces Maya, and it refers to the book."),
    ("What is a subject in a sentence?", "The subject tells who or what the sentence is about. In 'The small bird sings,' the subject is 'The small bird.'"),
    ("What is a predicate?", "The predicate says something about the subject and normally contains the verb. In 'The small bird sings loudly,' the predicate is 'sings loudly.'"),
    ("How do I make a complete sentence?", "A complete sentence expresses a finished thought and normally has a subject and a predicate. 'The student laughed.' is complete; 'Because the student' is not."),
    ("What is subject-verb agreement?", "Subject-verb agreement means the verb must agree with its subject in number. Use 'The dog runs' for one dog and 'The dogs run' for more than one dog."),
    ("When do I use a or an?", "Use a before a consonant sound and an before a vowel sound. Say 'a university' because university begins with a /y/ sound, and 'an hour' because the h is silent."),
    ("What is the difference between their, there, and they're?", "Their shows ownership, there refers to a place or introduces an idea, and they're means 'they are.' Example: They're putting their bags over there."),
    ("What is the difference between your and you're?", "Your shows ownership, as in 'your notebook.' You're means 'you are,' as in 'you're ready.'"),
    ("What is the difference between its and it's?", "Its shows ownership: 'The cat moved its tail.' It's means 'it is' or 'it has': 'It's raining.'"),
    ("When should I use a comma?", "Use commas to separate items in a list, after many introductory phrases, and between parts of some compound sentences. Do not place a comma between a subject and its verb."),
    ("When do I use an apostrophe?", "Use an apostrophe in contractions, such as don't, and to show possession, such as the teacher's desk. Ordinary plural nouns usually do not need an apostrophe."),
    ("What is a paragraph?", "A paragraph is a group of related sentences about one main idea. A clear paragraph often starts with a topic sentence, supports it with details, and ends with a concluding thought."),
    ("What is a topic sentence?", "A topic sentence states the main point of a paragraph. The other sentences should explain, support, or give evidence for that point."),
    ("What is a synonym?", "A synonym is a word with the same or a similar meaning. 'Begin' and 'start' are synonyms in many contexts, although word choice can change the tone."),
    ("What is an antonym?", "An antonym is a word with an opposite meaning. 'Ancient' and 'modern' are antonyms."),
    ("What is a homophone?", "Homophones sound alike but have different meanings or spellings. 'Flour' and 'flower' are examples."),
    ("What is a prefix?", "A prefix is a word part added to the beginning of a word to change its meaning. The prefix re- often means again, as in rewrite."),
    ("What is a suffix?", "A suffix is a word part added to the end of a word. Adding -less to hope makes hopeless, meaning without hope."),
    ("What does context mean when reading?", "Context is the surrounding information that helps explain a word or idea. Read the sentence before and after an unfamiliar word for clues."),
    ("How can I figure out an unfamiliar word?", "Read the whole sentence, look for examples or contrast words, identify familiar word parts, and check a reliable dictionary. If several meanings fit, use the surrounding paragraph to choose."),
    ("What is a main idea?", "The main idea is the central point a passage communicates. Details support it by giving examples, reasons, or evidence."),
    ("What is an inference?", "An inference is a conclusion drawn from clues and what you already know. It should be supported by evidence, not by a random guess."),
    ("What is the difference between a fact and an opinion?", "A fact is a claim that can be checked against evidence. An opinion expresses a belief or judgment. Some statements mix both, so examine each part."),
    ("What is a metaphor?", "A metaphor describes one thing as another to make a comparison. 'The classroom was a zoo' suggests it was noisy or chaotic; it is not a literal claim."),
    ("What is a simile?", "A simile compares two things using words such as like or as. 'The clouds looked like cotton' is a simile."),
    ("What is an idiom?", "An idiom is an expression whose meaning is not always clear from its individual words. 'Break the ice' means to help people feel comfortable starting a conversation."),
    ("What does reluctant mean?", "Reluctant means unsure or unwilling to do something. Example: 'He was reluctant to speak in front of the class.'"),
    ("What does enormous mean?", "Enormous means extremely large. Example: 'An enormous tree shaded the playground.'"),
    ("What is the difference between affect and effect?", "Affect is usually a verb meaning to influence. Effect is usually a noun meaning a result. Example: 'Rain can affect travel. One effect is a delay.'"),
    ("What is the difference between then and than?", "Then relates to time or sequence: 'We ate, then we left.' Than is used for comparisons: 'This book is longer than that one.'"),
    ("What is the difference between lose and loose?", "Lose is a verb meaning to misplace or fail to win. Loose is an adjective meaning not tight. Example: 'Do not lose the loose button.'"),
    ("How do I make writing clearer?", "Put the main point early, use specific words, keep sentences focused, remove repeated ideas, and explain unfamiliar terms. Read the result aloud to find awkward wording."),
    ("How can I make a request polite?", "Use a respectful phrase and state what you need clearly. For example, change 'Send the file now' to 'Could you please send me the file when you have a chance?'"),
    ("How do I summarize a passage?", "Identify the main idea and the most important supporting points. Write them briefly in your own words, leave out minor details, and do not add information that the passage never stated."),
    ("How do I check whether a sentence is grammatically correct?", "Find the subject and verb, check that they agree, make sure the sentence expresses a complete thought, and review punctuation and word choice. Read it aloud as a final check."),
    ("What should I do if a word has several meanings?", "Use the context to identify which meaning fits. For example, bank can mean a financial institution or the land beside a river; nearby words usually clarify the intended sense."),
    ("What is past tense?", "Past tense describes an action or state that happened before now. 'She walked home' uses the past-tense verb walked."),
    ("What is present tense?", "Present tense describes something happening now or something generally true. 'They play chess' is present tense."),
    ("What is future tense?", "Future meaning can be expressed with words such as will. 'I will study tomorrow' describes an action planned for a later time."),
    ("How do I keep a conversation going?", "Respond to the other person's actual point, add a related thought, and ask one relevant follow-up question. Avoid changing the subject without a reason."),
    ("What should I do when I do not understand a question?", "Identify the part you understand, then ask for clarification about the unclear word or requirement. Do not pretend to understand; a short clarifying question is useful."),
    ("How should I correct someone's English kindly?", "Show a natural corrected version and briefly explain the change. Be respectful, focus on the sentence rather than the person, and preserve the speaker's intended meaning."),
    ("What is active listening?", "Active listening means paying attention to what someone says, checking that you understood, and responding to their point. You can paraphrase their idea or ask a focused question."),
    ("How can I tell whether a source is reliable?", "Check who created it, what evidence it provides, when it was published or updated, and whether independent trustworthy sources agree. A confident tone alone does not make a claim reliable."),
    ("What is the difference between a summary and a paraphrase?", "A summary gives the main points in a shorter form. A paraphrase restates a particular idea in different words and can be close to the original length."),
]


def build_examples():
    for question, answer in LESSONS:
        yield f"User: {question}\nRUS: {answer} {END}"
        yield f"User: Explain this in simple English: {question}\nRUS: {answer} {END}"


def main():
    parser = argparse.ArgumentParser(description="Create RUS original English-foundation training examples.")
    parser.add_argument("--output", default="data/raw/rus_english_foundations.txt")
    parser.add_argument("--manifest", default="data/sources.csv")
    args = parser.parse_args()

    output = Path(args.output)
    manifest = Path(args.manifest)
    output.parent.mkdir(parents=True, exist_ok=True)
    examples = list(build_examples())
    output.write_text("\n\n".join(examples) + "\n", encoding="utf-8")

    manifest.parent.mkdir(parents=True, exist_ok=True)
    columns = ["filename", "source", "license", "permission_confirmed", "category", "source_url", "version_or_revision", "accessed_date", "attribution_notes"]
    rows = []
    if manifest.exists():
        with manifest.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames:
                columns = reader.fieldnames
            rows = list(reader)
    if not any(row.get("filename") == output.name for row in rows):
        entry = {
            "filename": output.name,
            "source": "Original RUS-AI English foundations curriculum",
            "license": "Original project-authored content; RUS-AI project license",
            "permission_confirmed": "yes",
            "category": "english_language_learning",
            "source_url": "",
            "version_or_revision": "1.0",
            "accessed_date": "",
            "attribution_notes": "Written for RUS-AI; no third-party text copied",
        }
        rows.append({column: entry.get(column, "") for column in columns})
    with manifest.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(examples)} original English lesson dialogues from {len(LESSONS)} curated lessons to {output}.")
    print(f"Registered {output.name} in {manifest} as original project-authored material.")
    print("This creates training data; run corpus preparation and neural training before expecting model improvements.")


if __name__ == "__main__":
    main()
