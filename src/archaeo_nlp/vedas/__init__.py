"""Scrape and normalize Hindu Veda texts from sacred-texts.com for NLP."""

from archaeo_nlp.vedas.scraper import VedaScraper, scrape_vedas

__all__ = ["VedaScraper", "scrape_vedas"]
