import unittest
from types import SimpleNamespace

from llm_service import ChatService, EmptyModelOutput, OpenAIResponsesAdapter


class FakeResponses:
    def __init__(self, output_text="Risposta", request_id="req_test"):
        self.output_text = output_text
        self.request_id = request_id
        self.last_request = None

    def create(self, **kwargs):
        self.last_request = kwargs
        return SimpleNamespace(
            output_text=self.output_text,
            _request_id=self.request_id,
        )


class AdapterTests(unittest.TestCase):
    def test_maps_request_and_response_without_network(self):
        responses = FakeResponses()
        client = SimpleNamespace(responses=responses)
        service = ChatService(OpenAIResponsesAdapter(client, model="configured-model"))

        result = service.answer(" Domanda ")

        self.assertEqual(result.text, "Risposta")
        self.assertEqual(result.provider_request_id, "req_test")
        self.assertEqual(responses.last_request["model"], "configured-model")
        self.assertEqual(responses.last_request["input"], "Domanda")

    def test_rejects_empty_provider_output(self):
        client = SimpleNamespace(responses=FakeResponses(output_text="   "))
        service = ChatService(OpenAIResponsesAdapter(client, model="configured-model"))

        with self.assertRaises(EmptyModelOutput):
            service.answer("Domanda")

    def test_rejects_empty_question_before_call(self):
        responses = FakeResponses()
        service = ChatService(
            OpenAIResponsesAdapter(SimpleNamespace(responses=responses), model="model")
        )

        with self.assertRaises(ValueError):
            service.answer("   ")
        self.assertIsNone(responses.last_request)


if __name__ == "__main__":
    unittest.main()

