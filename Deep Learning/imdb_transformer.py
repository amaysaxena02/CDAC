# Transformer encoder for IMDB sentiment classification (Keras / TensorFlow 2.x)
import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers

VOCAB, MAXLEN, D, HEADS, FF = 20000, 200, 64, 4, 128

(x_train, y_train), (x_val, y_val) = keras.datasets.imdb.load_data(num_words=VOCAB)
x_train = keras.utils.pad_sequences(x_train, maxlen=MAXLEN)
x_val = keras.utils.pad_sequences(x_val, maxlen=MAXLEN)

class TokenAndPosition(layers.Layer):
    def __init__(self, maxlen, vocab, d):
        super().__init__()
        self.tok = layers.Embedding(vocab, d)
        self.pos = layers.Embedding(maxlen, d)
    def call(self, x):
        return self.tok(x) + self.pos(tf.range(tf.shape(x)[-1]))

class TransformerBlock(layers.Layer):
    def __init__(self, d, heads, ff, rate=0.1):
        super().__init__()
        self.att = layers.MultiHeadAttention(num_heads=heads, key_dim=d // heads)
        self.ffn = keras.Sequential([layers.Dense(ff, activation="relu"), layers.Dense(d)])
        self.n1 = layers.LayerNormalization(epsilon=1e-6)
        self.n2 = layers.LayerNormalization(epsilon=1e-6)
        self.d1, self.d2 = layers.Dropout(rate), layers.Dropout(rate)
    def call(self, x, training=False):
        x = self.n1(x + self.d1(self.att(x, x), training=training))   # self-attention + Add & Norm
        return self.n2(x + self.d2(self.ffn(x), training=training))   # feed-forward + Add & Norm

inp = layers.Input(shape=(MAXLEN,))
x = TokenAndPosition(MAXLEN, VOCAB, D)(inp)
x = TransformerBlock(D, HEADS, FF)(x)
x = layers.GlobalAveragePooling1D()(x)
x = layers.Dropout(0.1)(x)
x = layers.Dense(20, activation="relu")(x)
x = layers.Dropout(0.1)(x)
out = layers.Dense(1, activation="sigmoid")(x)

model = keras.Model(inp, out)
model.compile("adam", "binary_crossentropy", metrics=["accuracy"])
history = model.fit(x_train, y_train, batch_size=32, epochs=2, validation_data=(x_val, y_val))
