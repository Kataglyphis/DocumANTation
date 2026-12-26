# Example CV

A CV and a cover letter with placeholder text, in English and German. This repository is public, so keep your real CV
in a private one ([how](../../docs/getting-started.md#cv)).

| File | Contents |
| --- | --- |
| `cv.tex` | The document: header, contact details and footer |
| `profiles/<name>.tex` | One per application: the line under the name, and the sections it shows |
| `section_*.tex` | The sections, each in both languages. Every profile shares them |
| `letters/<name>.tex` | The letter that goes with the profile of the same name |

```bash
make cv                    # English
make cv CV_LANG=german     # German
make letter                # the letter for the default profile
```

Edit both languages when you change a section. The name, the contact details, the colours and the fonts come from
[`style/`](../../style/README.md).

## Attribution

The `myCV_METADATA` class derives from Christophe Roger's
[YAAC / Awesome Source CV](https://github.com/darwiin/yaac-another-awesome-cv), itself based on a template by
Alessandro Plasmati. The class is under the LPPL and the section templates under CC BY-SA 4.0. Keep both notices.
