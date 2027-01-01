# Teacher email summaries

Summaries are optional. Everything else works without them, and you can change who writes them, or turn them off, in Settings.

| | Built in (desktop app only) | Google Gemini | Your own AI |
|---|---|---|---|
| Where teacher emails go | Nowhere: they stay on your computer | To Google | Nowhere: they stay on your computer or home network |
| Cost | Free | Free | Free, if your computer can run it |
| Emails about private topics | Usually hidden, but [it misses some](../evals/README.md) | Held back, as described below | Summarized too |
| What you need | Nothing | A free key from Google | A program such as Ollama or LM Studio |

## Built in

The desktop app's own AI runs on your computer. It was tested on 141 invented school emails. It hid all 30 private ones about a child and wasn't fooled by any of the 17 written to trick it, but it hid only 5 of 9 about a family's money troubles. [See every result, including what it got wrong](../evals/README.md).

A slow computer can take a long time to get through the first month of email. The app hasn't been timed on one, or on a graphics card with 4 GB.

## Google Gemini

**Gemini** sends the text of teacher emails to Google's free Gemini service, along with parents' first names and your kids' names, grades and schools. Google may use this to improve its products, and people at Google may read it.

The app holds back emails that mention topics such as health, counseling, special education or discipline. **It looks for certain words, so it can miss some.** If that worries you, use your own AI or leave summaries off. Everything else still works.

## Your own AI

This runs on your computer instead of Google's. In Settings, choose **My own AI**. If you don't have one yet, choose **Check this computer**: the app looks for AI programs you already have, and helps you connect one. If there's none, it looks at the memory, graphics card and disk space, then suggests a free setup or tells you the computer isn't a good fit. The results stay on your computer, and the app doesn't install anything itself. The suggestion is Ollama, because it runs on both Mac and Windows and starts by itself. You'd download it and paste one command, which Settings shows you.

| Program | Runs on | Usual address | Good to know |
|---|---|---|---|
| Ollama | Mac, Windows | `http://localhost:11434` | Starts by itself |
| LM Studio | Mac, Windows | `http://localhost:1234` | Turn on its server, and set it to run when you log in |
| oMLX | Mac with an Apple chip | `http://localhost:8000` | May ask for a key |
| Jan | Mac, Windows | `http://localhost:1337` | Turn on its Local API Server |
| Lemonade | Mac, Windows | `http://localhost:13305` | Made with AMD computers in mind |
| llama.cpp | Mac, Windows | `http://localhost:9931`, or `8080` in older versions | For people comfortable with commands |
| Unsloth | Mac, Windows | `http://localhost:8888` | Needs a key, and is mainly for training models |

Hermes Agent and LM Studio Bionic aren't on the list because they're agents: they use an AI model to carry out tasks. The app only needs the model, so connect it to the program that runs the model instead.

If you already run AI, enter its address from the table. The app tries it with a made-up email before saving it.

- The program needs an OpenAI-compatible address (`/v1/chat/completions`).
- The app refuses addresses on the public internet. Some programs also offer cloud models. The app refuses the ones marked that way by Ollama, Jan and Lemonade, but it can't recognize every one, so **pick a model that runs on your own computer**.
- A slow computer may need several updates to get through the first month of email.
- As a rough guide, you need a Mac with an Apple chip and 16 GB of memory, or a Windows PC with 16 GB of memory and an NVIDIA or AMD graphics card with 8 GB of its own.
- Your own AI gets only the first 6,000 characters or so of each email, so the end of a very long one can be missed.
- This is new, and **hasn't been tried with a real AI program yet**. The suggestions are estimates from memory size, not speed tests.
