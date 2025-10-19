Here is what we are going to do: we create a product called Pikapod
this is a video podcast creation tool

It has two parts: web app (react js) and python/fastapi backend

Web app has two main parts: 
1. a podcast creation screen that allows a user to input a promp that describes the podcast, select podcast characters from a list of predefined characters, define podcast length (default 3 minutes, max 10 minutes), define optional podcast title
2. Generated podcasts library
3. Podcast playing page where user can watch the podcast and can CALL into the podcast to talk to the hosts. It will work the following way - the call in popup will come up and the podcast video will pause. A rining sound will play while connecting to the hosts. The Call in functionality will be implemented using Elevenalbs conversational avatars (with the same avatar voices as in the podcast)

THere will be no user management, login etc
The backed logic will be - get user prompt, use LLM to generate a script for a podcast, use the video engine to generate the podcast and save it to the filesystem

Stack:
Python for backend, fast api, heygen for video, elevenlabs for audio, gemini as main LLM for podcast script generation, LangChain/LangGraph for agentic ai
react for frontend
No databases - everything should be stored in text/json files

DO not generate any documentation, tests, readmes etc




