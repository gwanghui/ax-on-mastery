import base64
import copy
from io import BytesIO
from PIL import Image
from matplotlib import pyplot as plt
from .common_utils import print_ww
from .common_utils import print_html


def show_context_documents(context_list, limit=10):
    context_list = copy.deepcopy(context_list)

    if type(context_list) == tuple: context_list=context_list[0]
    for idx, context in enumerate(context_list):

        if idx < limit:

            category = "None"
            if "category" in context.metadata:
                category = context.metadata["category"]

            print("\n-----------------------------------------------")
            if category != "None":
                print(f"{idx+1}. Category: {category}, Chunk: {len(context.page_content)} Characters")
            else:
                print(f"{idx+1}. Chunk: {len(context.page_content)} Characters")
            print("-----------------------------------------------")

            if category == "Image" or (category == "Table" and "image_base64" in context.metadata):
                img = Image.open(BytesIO(base64.b64decode(context.metadata["image_base64"])))
                plt.imshow(img)
                plt.show()
                context.metadata["image_base64"], context.metadata["origin_image"] = "", ""

            context.metadata["orig_elements"] = ""
            print_ww(context.page_content)
            if "text_as_html" in context.metadata: print_html(context.metadata["text_as_html"])
            print_ww("metadata: \n", context.metadata)
        else:
            break
