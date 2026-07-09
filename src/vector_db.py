import os

import chromadb
from sentence_transformers import CrossEncoder, SentenceTransformer

from src.config import EMBEDDING_MODEL_NAME, RERANKER_MODEL_NAME
from src.data_loader import read_chunks

COLLECTION_NAME = "code_du_travail"


class VectorDB:
	def __init__(self, vector_db_path="", corpus_df=None):
		self.reranker = CrossEncoder(RERANKER_MODEL_NAME)

		if os.path.exists(vector_db_path):
			self.load_vector_db(vector_db_path)

		elif corpus_df is not None and not corpus_df.empty:
			self.create_vector_db(vector_db_path, corpus_df)

		else:
			raise ValueError("No vector DB found at vector_db_path and no corpus_df provided to create one")


	def load_vector_db(self, vector_db_path):
		print("Loading Vector DB")
		self.chroma_vector_db = chromadb.PersistentClient(path=vector_db_path)
		collection = self.chroma_vector_db.get_collection(name=COLLECTION_NAME)

		if "embedding_model" in collection.metadata:
			self.sentence_transformers_object = SentenceTransformer(collection.metadata["embedding_model"])
		else:
			raise Exception("Error : we miss the embeddings model's name information")


	def create_vector_db(self, vector_db_path, corpus_df):
		print("Creating Vector DB")
		self.sentence_transformers_object = SentenceTransformer(EMBEDDING_MODEL_NAME)

		self.chroma_vector_db = chromadb.PersistentClient(path=vector_db_path)

		collection = self.chroma_vector_db.get_or_create_collection(
			name=COLLECTION_NAME,
			metadata={
				"embedding_model": EMBEDDING_MODEL_NAME
			}
		)

		ids = corpus_df["chunk_id"].tolist()
		documents = corpus_df["chunk_text"].tolist()

		# On n'embedde que le titre + le texte de l'article, sans la longue
		# chaîne hiérarchique (subtitles), pour éviter de diluer/tronquer le
		# contenu juridique utile dans le vecteur.
		embedding_texts = [
			f"Code du travail - Article {number}\n{text}"
			for number, text in zip(corpus_df["number"], corpus_df["text"])
		]
		embeddings = self.get_embeddings(embedding_texts)

		metadatas = [
			{
				"doc_id": row["doc_id"],
				"number": row["number"],
				"title": row["full_title"],
				"subtitles": row["subtitles"],
				"status": row["status"],
				"text": row["text"],
			}
			for _, row in corpus_df.iterrows()
		]

		# chromadb caps the size of a single add() call, so we insert in batches.
		batch_size = self.chroma_vector_db.get_max_batch_size()
		for start in range(0, len(ids), batch_size):
			end = start + batch_size
			collection.add(
				ids=ids[start:end],
				documents=documents[start:end],
				embeddings=embeddings[start:end],
				metadatas=metadatas[start:end],
			)


	def get_embeddings(self, chuncks):
		embeddings = self.sentence_transformers_object.encode(
			chuncks,
			batch_size=64,
			normalize_embeddings=True,
			show_progress_bar=True
		).tolist()
		return embeddings



	def retrieve(self, question, n=3):
		embedded_question = self.get_embeddings([question])

		collection = self.chroma_vector_db.get_collection(COLLECTION_NAME)

		results = collection.query(query_embeddings=embedded_question, n_results=n)

		return results["ids"][0], results["documents"][0], results["metadatas"][0]


	def rerank(self, query, candidates, top_k=5):
		"""candidates : liste de (document, metadata). Renvoie les top_k mieux classés par le cross-encoder."""
		if not candidates:
			return []

		documents = [document for document, _ in candidates]
		scores = self.reranker.predict([(query, document) for document in documents])
		ranked_indices = scores.argsort()[::-1][:top_k]

		return [candidates[i] for i in ranked_indices]



if __name__ == "__main__":
	vector_db_path = "chroma_code_du_travail"

	# On n'indexe que les articles en vigueur pour éviter de retrouver du droit abrogé.
	corpus_df = read_chunks(status="VIGUEUR")

	vector_db_object = VectorDB(vector_db_path, corpus_df)

	print(vector_db_object.retrieve(question="Quelle est la durée légale du travail hebdomadaire ?"))
