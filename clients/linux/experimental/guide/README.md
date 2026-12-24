# Experimental Linux Guide

An early GTK 3 interface for Freefall's Linux client.

## Capabilities

- Graphical Guide controls
- Click-through instruction captions
- Synthetic demonstration mode
- Private application selection by process ID
- Experimental Ollama vision provider integration
- Session cancellation

## Requirements

- Linux with X11
- GTK 3
- Python GI
- Python Cairo
- Rust
- Freefall Python environment
- Ollama for the optional local model

## Build

From the repository root:

    make venv

    cargo build --locked --release --manifest-path clients/Cargo.toml -p freefall-linux

## Launch

    /usr/bin/python3 clients/linux/experimental/guide/panel.py

## Current limitations

The prototype uses the testing brain launcher.

Decision and speech components remain simulated.

Real application sharing uses the original client's terminal
consent flow.

Full voice support, interactive drawing, graphical Drive
authorization and production validation remain unfinished.

## Contributor

Charles Castillo (@mrcodeislife718)
