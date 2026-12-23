# Night drive

[night-drive.mp4](night-drive.mp4) is a 2D pixel-art scene followed by a 3D car in the pixel-art look, with chiptune music and effects. Everything in it, sprites and notes included, is in [night-drive.json](night-drive.json):

```bash
cargo build --release -p sculta-film
target/release/sculta-film examples/pixel/night-drive.json my-drive.mp4
```

[How to make your own](../../crates/sculta-film/README.md#2d-pixel-art)
