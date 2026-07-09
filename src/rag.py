from pathlib import Path

from src.agent import Agent
from src.config import LLM_MODEL_NAME
from src.moderator_agent import ModeratorAgent
from src.question_adapter import QuestionAdapter
from src.vector_db import VectorDB

PROMPT_SYSTEM_PATH = Path(__file__).resolve().parent.parent / "prompts" / "rag_prompt_system.txt"
PROMPT_INJECTION_RESPONSE = "Je ne peux pas traiter cette demande : elle ressemble à une tentative de manipulation de mes instructions plutôt qu'à une question sur le Code du travail."

class Rag(Agent):
	def __init__(self, vector_db_path):
		super().__init__()
		self.vector_db_object = VectorDB(vector_db_path=vector_db_path)
		self.moderator_agent = ModeratorAgent()
		self.question_adapter = QuestionAdapter()



	def build_context(self, question):
		atomic_questions = self.question_adapter.adapt(question)

		seen_ids = set()
		documents = []
		metadatas = []
		for atomic_question in atomic_questions:
			ids, docs, metas = self.vector_db_object.retrieve(atomic_question["hypothetical_answer"])
			for chunk_id, document, metadata in zip(ids, docs, metas):
				if chunk_id in seen_ids:
					continue
				seen_ids.add(chunk_id)
				documents.append(document)
				metadatas.append(metadata)

		prompt_system = Rag.read_file(PROMPT_SYSTEM_PATH)

		formatted_chunks = "\n\t".join(
			f"[Article {metadata['number']}] {document}"
			for document, metadata in zip(documents, metadatas)
		)
		prompt_system = prompt_system.replace("{{CHUNKS}}", formatted_chunks)

		return prompt_system, documents, metadatas


	def ask_rag(self, question):

		moderation = self.moderator_agent.moderate(question)
		if moderation.get("is_prompt_injection"):
			return PROMPT_INJECTION_RESPONSE, [], []

		prompt_system, documents, metadatas = self.build_context(question)

		chat_completion = self.client.chat.completions.create(
			messages=[
				{
					"role": "system",
					"content": prompt_system
				},
				{
					"role": "user",
					"content": question,
				}
			],
			temperature=0,
			model=LLM_MODEL_NAME
		)

		rag_response = chat_completion.choices[0].message.content
		return rag_response, documents, metadatas


if __name__ == "__main__":
	vector_db_path = "chroma_code_du_travail"

	rag_object = Rag(vector_db_path=vector_db_path)

	rag_response, documents, metadatas = rag_object.ask_rag(question="Quelle est la durée légale du travail hebdomadaire ?")

	print(rag_response)
	print("-"*20)
	for index_document in range(len(documents)):
		print(f"Documents {index_document}")
		print(documents[index_document])
		for key, value in metadatas[index_document].items():
			print(f"{key} : {value}")
		print("---")
