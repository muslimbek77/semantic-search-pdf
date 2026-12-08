from django.test import SimpleTestCase
from documents.services.text_chunker import chunk_text, chunk_pages, normalize_text
import re


class WordOffsetTokenizer:
    def __call__(self, text, **kwargs):
        return {"offset_mapping": [(match.start(), match.end()) for match in re.finditer(r"\S+", text)]}

class ChunkerTests(SimpleTestCase):
    def test_overlap_and_page_preservation(self):
        text = " ".join(f"so'z{i}" for i in range(12))
        chunks = chunk_text(text, chunk_size=5, overlap=2)
        self.assertEqual(len(chunks), 4)
        self.assertEqual(chunks[0].split()[-2:], chunks[1].split()[:2])
        mapped = chunk_pages([(4, text), (8, "Yangi sahifa")], 5, 2)
        self.assertEqual({entry["page_number"] for entry in mapped[:4]}, {4})
        self.assertEqual(mapped[-1]["page_number"], 8)

    def test_whitespace_normalization_preserves_uzbek_letters(self):
        self.assertEqual(normalize_text("Oʻzbek\n тили"), "Oʻzbek тили")

    def test_token_chunks_respect_overlap_and_keep_word_boundaries(self):
        text = " ".join(f"so'z{i}" for i in range(12))
        chunks = chunk_text(text, chunk_size=5, overlap=2, tokenizer=WordOffsetTokenizer())
        self.assertEqual(len(chunks), 4)
        self.assertEqual(chunks[0].split()[-2:], chunks[1].split()[:2])
        self.assertTrue(all(word.startswith("so'z") for chunk in chunks for word in chunk.split()))
