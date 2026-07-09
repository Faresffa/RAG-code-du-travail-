import json
from pathlib import Path

from src.agent import Agent
from src.config import LLM_MODEL_NAME

PROMPT_SYSTEM_PATH = Path(__file__).resolve().parent.parent / "prompts" / "question_adapter_prompt_system.txt"


class QuestionAdapter(Agent):
	def __init__(self):
		super().__init__()
		self.system_prompt = Agent.read_file(PROMPT_SYSTEM_PATH)

	def adapt(self, question: str) -> list[dict]:
		response = self.client.chat.completions.create(
			model=LLM_MODEL_NAME,
			messages=[
				{"role": "system", "content": self.system_prompt},
				{"role": "user", "content": question},
			],
			response_format={"type": "json_object"},
			temperature=0,
		)

		result = json.loads(response.choices[0].message.content)
		return result["questions"]


if __name__ == "__main__":
	adapter = QuestionAdapter()

	question = "Euh du coup c'est quoi la durée légale du travail, et sinon c'est quoi les règles pour les heures supplémentaires ?"
	for item in adapter.adapt(question):
		print(item["question"])
		print("->", item["hypothetical_answer"])
		print("---")
