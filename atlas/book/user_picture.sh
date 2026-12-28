# user_picture.sh SLUG FILE.png : a picture the user brought takes the place of the drawn one. Any shape. Then: python book/pack.py
mkdir -p book/art_old; cp -n book/art/$1.svg book/art_old/; cp "$2" book/art_user/$1.png
