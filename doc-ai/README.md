# Doc AI · Financial tables from PDF to Excel

I built Doc AI for a common accounting task. Someone has to turn tables in a financial report into a spreadsheet, then check whether every amount sits under the right heading. My Python application pairs the original table with the extracted grid and highlights cells that need review.

## Run the open-source verifier

I released the [Python verifier](https://github.com/AMISH2305/AMISH2305/tree/doc-ai-verifier) under Apache 2.0. Try the example locally with Python 3.10 or newer. It uses the standard library and synthetic data.

```sh
git clone --single-branch --branch doc-ai-verifier https://github.com/AMISH2305/AMISH2305.git Doc-AI
cd Doc-AI
python3 -m docai_verify examples/swapped.json
python3 -m unittest discover -s tests
```

## One failure a transcription score misses

![A synthetic financial statement with 42,000 and 57,000 in the costs row. The extraction reverses the years and both cells are flagged.](column-check.svg)

I ran the number verifier twice on a synthetic table. The first extraction preserved the source. In the second, I deliberately reversed the costs for 2024 and 2025.

| Input | Exact numbers recovered | Column flags |
| --- | ---: | ---: |
| Control | 6 / 6 | 0 |
| Costs reversed | 6 / 6 | **2** |

The verifier matches amounts against the text layer of a digital PDF and retains their bounding boxes. For a regular column, it estimates the typical left and right edges from the median positions of the values. A matched amount outside that band can still be a valid number in the wrong column.

The reviewer can inspect the flagged cell alongside the original. This matters for centred headings and irregular layouts, where a warning can be a false positive.

[Inspect the source values, bounding boxes and verification results](example.json)

## From page to spreadsheet

1. **Identify the page type.** On digital PDFs I use embedded text and page coordinates. For scans I use OCR and route the result to a person for review.
2. **Reconstruct the table.** A layout model detects candidate tables. On digital pages, Table Transformer identifies rows, columns and spanning cells.
3. **Check and export.** I compare numbers and their positions against the source where available. The workbook includes highlighted cells and a sheet explaining the checks.

## How much did fine-tuning help?

I used MLX and LoRA to adapt a 4-bit Qwen3-VL-2B model for table transcription. I evaluated the base and adapted models on the same 100 held-out PubTabNet images, using the same prompt, image scale and decoding settings.

| Table transcription metric | Base | Fine-tuned |
| --- | ---: | ---: |
| Mean exact-number recall | 79.4% | **95.1%** |
| Tables containing every reference number | 36 / 100 | **62 / 100** |
| Outputs that parsed as tables | 91 / 100 | **100 / 100** |

For each table, I removed thousands separators and counted repeated numbers separately. I calculated the fraction of reference numbers recovered, then averaged the scores across tables. Each table carried equal weight.

Extra numbers and incorrect placement can both escape this metric. The example above illustrates why I keep the transcription benchmark separate from the spreadsheet checks.

### A model change I decided against

In a separate PyTorch experiment, I fine-tuned Table Transformer using a dataset of 4,000 synthetic tables. On 45 evaluation crops, header accuracy rose from 82.6% to 88.5% while complete table matches fell from 18 to 16. I kept the original model as the default.

**Project scope** · This case study includes aggregate results and a synthetic verification example. The remaining application code, model weights and original documents stay private.

[More projects by Amish Nair](https://github.com/AMISH2305)
