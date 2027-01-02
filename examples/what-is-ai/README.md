# What is AI?

[what-is-ai.mp4](what-is-ai.mp4): a vertical, narrated 3D explainer of about a minute. Mia asks, Bit the robot answers. Every object is a Sculta model and every frame is ray traced by `sculta-film`; captions and panels are drawn on top.

| File | What it is |
|---|---|
| `models.py` | Writes the `.sculta` models (characters, room, stage, props) and builds their `.glb` files |
| `film.py` | The script, timing, acting, cameras and sound effects, one function per shot |
| `finish.py` | Captions, panels, music and the final mix |

```bash
cargo build --release -p sculta-cli -p sculta-film
pip install numpy pillow soundfile kokoro-onnx
python3 models.py
KOKORO_MODEL=kokoro-v1.0.onnx KOKORO_VOICES=voices-v1.0.bin python3 film.py voices
python3 film.py render --draft      # quick and grainy; --fast is how the video here was mostly made; neither = full quality, slow
python3 film.py finish
```

The voice files are on the [kokoro-onnx releases page](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0). Captions use the Inter font (`FONTS` sets its folder). Mouths and timing follow the recorded lines, so a changed line in `SCRIPT` needs `voices`, `render` and `finish` again.

## Where the facts come from

| In the film | Source |
|---|---|
| A machine-based system that, for goals people set, makes predictions, recommendations or decisions | [NIST glossary](https://csrc.nist.gov/glossary/term/artificial_intelligence) |
| The name was coined in a 1955 proposal for the 1956 Dartmouth workshop | [Dartmouth](https://ai.dartmouth.edu/our-story), [Stanford](https://www-formal.stanford.edu/jmc/slides/dartmouth/dartmouth/node1.html) |
| Neural networks: layers of simple units; training adjusts the connection weights | [MIT News](https://news.mit.edu/2017/explained-neural-networks-deep-learning-0414), [IBM](https://www.ibm.com/think/topics/backpropagation) |
| Language models learn to predict what comes next, and can state false things confidently | [OpenAI](https://openai.com/index/why-language-models-hallucinate/), [NIST AI 600-1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) |

The scores in the "THE CAT SAT ON THE ..." shot are made up to show the idea.
