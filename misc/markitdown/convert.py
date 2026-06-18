from markitdown import MarkItDown

markitdown = MarkItDown()
# result = markitdown.convert("../../book/notebooks/data/hyundaicapital/현대캐피탈_감사보고서_2024_KO.pdf")
result = markitdown.convert("../../book/notebooks/data/hyundaicapital/현대캐피탈_IR자료_2024_KO.pdf")
print(result.text_content)
