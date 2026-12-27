# Rendering evidence

This page records the bounded real-builder evidence matrix. It does not describe general output support.

## Scope

Only B1/B2 builder evidence on disposable inputs is rated; other output targets,
strict/brand parity, PowerPoint/LibreOffice/browser visual rendering, production
workspaces and published artifacts are outside scope.
Lane wiring is not a historical CI-pass receipt.

The deck path uses real `deck()`, `build_pandoc_cmd()` and `finalize()` calls.
The Sphinx path uses real `build_main(-W)` calls. The tests inspect final PPTX
packages and HTML navigation and structure, not visual rendering.

## Matrix

Edit [`docs/parity.toml`](parity.toml), then regenerate this block with the hub:

```bash
python3 ../ANTfrastructure/linux/scripts/parity_manifest.py --root . --write
```

<!-- parity-matrix:begin -->
<!-- Rendered from docs/parity.toml by the hub's parity_manifest.py --write; edit the manifest. -->

| Feature | Deck builder → PPTX (Pandoc + finalize (software)) | Sphinx builder → HTML (Sphinx -W (software)) |
| --- | :---: | :---: |
| B1 Real builder emits and inspects final artifact | yes | yes |
| B2 Emitted artifact navigation and structure | yes | yes |

`yes` a test proves it, `part` a test proves part and a row closes the rest, `no` a row closes it, `n/a` approved as not applicable.

<!-- parity-matrix:end -->

## Evidence command

Put the Dockerfile-pinned Pandoc on `PATH` with the disposable download and
extraction in `scripts/ci-checks.sh`; do not install it globally.
Run the four node IDs together. The deck B1 node has two cases; the other nodes
have one each. A valid evidence run reports five passed and zero skipped.

```bash
extras="$(bash scripts/python_extras.sh)"
read -r -a python_extras <<<"${extras}"
uv run --locked "${python_extras[@]}" pytest -q \
  tests/test_deck_package.py::test_a_built_deck_holds_no_part_that_nothing_names \
  tests/test_deck_package.py::test_a_deck_with_a_section_keeps_its_contents_slide \
  tests/test_pages.py::test_the_start_page_opens_with_name_tagline_and_first_steps \
  tests/test_pages.py::test_a_quick_start_on_the_page_is_the_first_step_without_a_guide
```
