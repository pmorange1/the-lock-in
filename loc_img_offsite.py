import base64
from loc_img_offsite_a import PART as A
from loc_img_offsite_b import PART as B
NAME = "offsite"
DATA = base64.b64decode(A + B)
