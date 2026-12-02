import unittest

from app.main import AGENT_FILES, choose_agents, load_agent


class AgentRoutingTests(unittest.TestCase):
    def test_code_task_selects_programmer(self):
        self.assertIn("programmer", choose_agents("Write a GDScript player movement system in Godot"))

    def test_story_task_selects_narrative(self):
        self.assertIn("narrative", choose_agents("Create the lore and dialogue for the main character"))

    def test_general_task_gets_default_team(self):
        selected = choose_agents("I need help with something")
        self.assertTrue(selected)
        self.assertLessEqual(len(selected), 5)

    def test_every_specialist_prompt_exists(self):
        for name in AGENT_FILES:
            with self.subTest(agent=name):
                self.assertTrue(load_agent(name).strip())


if __name__ == "__main__":
    unittest.main()
