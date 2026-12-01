*The problem*

A small team takes messy notes during meetings and never turns them into action items. Build them an internal tool that does it for them.
A user pastes raw meeting notes into the app. The backend sends them to an LLM, gets back a structured list of action items, saves them, and shows them in a list the user can work with.
What to build
•	A user can submit raw meeting notes as free text
•	The backend calls an LLM and gets back structured action items (not a wall of prose)
•	Notes and extracted action items are persisted
•	The UI shows the action items and lets the user mark them done
•	A README that gets a reviewer from unzipped folder to a running app
That's the whole required scope. It is deliberately small. We are more interested in how you handle the parts that go wrong than in how many features you ship.
