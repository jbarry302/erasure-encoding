import os
import tkinter as tk
from tkinter import filedialog, messagebox
import zfec
import hashlib

# Parameters: K = data shards, M = total shards
K = 10
M = 16
tolerated_loss = M - K


def split_file(filepath):
    filename = os.path.basename(filepath)  # keep extension
    base_dir = os.path.join(os.getcwd(), f"{filename}_chunks")
    chunks_dir = os.path.join(base_dir, "chunks")
    regen_dir = os.path.join(base_dir, "regenerated")

    os.makedirs(chunks_dir, exist_ok=True)
    os.makedirs(regen_dir, exist_ok=True)

    with open(filepath, "rb") as f:
        data = f.read()

    # Split file into K equal-sized blocks (with padding)
    block_size = (len(data) + K - 1) // K  # ceiling division
    blocks = [
        bytearray(data[i * block_size:(i + 1) * block_size])
        for i in range(K)
    ]

    # Pad last block if needed
    if len(blocks[-1]) < block_size:
        blocks[-1].extend(b"\x00" * (block_size - len(blocks[-1])))

    enc = zfec.Encoder(K, M)
    shares = enc.encode(blocks)

    # Save shares
    for idx, share in enumerate(shares):
        with open(os.path.join(chunks_dir, f"chunk_{idx:02d}.bin"), "wb") as f:
            f.write(share)

    # Save the original filename for reconstruction
    meta_path = os.path.join(base_dir, "original_filename.txt")
    with open(meta_path, "w") as f:
        f.write(filename)

    messagebox.showinfo(
        "Success",
        f"File split into {M} chunks (with {tolerated_loss} redundancy).\n"
        f"You can lose up to {tolerated_loss} chunks and still recover.\n\n"
        f"Chunks in: {chunks_dir}\nReconstructed will go in: {regen_dir}"
    )


def reconstruct_file(chunks_folder):
    base_dir = os.path.dirname(chunks_folder)
    regen_dir = os.path.join(base_dir, "regenerated")
    os.makedirs(regen_dir, exist_ok=True)

    # Read back original filename
    meta_path = os.path.join(base_dir, "original_filename.txt")
    if not os.path.exists(meta_path):
        messagebox.showerror("Error", "Missing metadata: original filename not found!")
        return
    with open(meta_path, "r") as f:
        original_filename = f.read().strip()

    # Collect chunk files
    chunk_files = sorted([
        os.path.join(chunks_folder, f)
        for f in os.listdir(chunks_folder)
        if f.startswith("chunk_")
    ])

    if len(chunk_files) < K:
        messagebox.showerror("Error", f"Need at least {K} chunks to reconstruct!")
        return

    shares, indices = [], []
    for f in chunk_files[:K]:
        with open(f, "rb") as fh:
            shares.append(bytearray(fh.read()))
        idx = int(os.path.basename(f).split("_")[1].split(".")[0])
        indices.append(idx)

    dec = zfec.Decoder(K, M)
    blocks = dec.decode(shares, indices)
    data = b"".join(blocks).rstrip(b"\x00")

    outpath = os.path.join(regen_dir, original_filename)
    with open(outpath, "wb") as f:
        f.write(data)

    messagebox.showinfo("Success", f"Reconstructed file saved at {outpath}")


# -------- Integrity Verification --------
def verify_files():
    src = filedialog.askopenfilename(title="Select Original File")
    if not src:
        return
    regen = filedialog.askopenfilename(title="Select Reconstructed File")
    if not regen:
        return

    with open(src, "rb") as f1, open(regen, "rb") as f2:
        hash1 = hashlib.sha256(f1.read()).hexdigest()
        hash2 = hashlib.sha256(f2.read()).hexdigest()

    if hash1 == hash2:
        messagebox.showinfo("Integrity Check", "✅ Files are IDENTICAL.")
    else:
        messagebox.showwarning("Integrity Check", "❌ Files differ!")


# ---------------- GUI ----------------
def select_file():
    filepath = filedialog.askopenfilename()
    if filepath:
        split_file(filepath)


def select_chunks_folder():
    chunks_folder = filedialog.askdirectory()
    if chunks_folder:
        reconstruct_file(chunks_folder)


root = tk.Tk()
root.title("File Split & Reconstruct (Erasure Coding)")

frame = tk.Frame(root, padx=20, pady=20)
frame.pack()

btn1 = tk.Button(frame, text="Select & Split File", command=select_file, width=35)
btn1.pack(pady=10)

btn2 = tk.Button(frame, text="Reconstruct from Chunks Folder", command=select_chunks_folder, width=35)
btn2.pack(pady=10)

btn3 = tk.Button(frame, text="Verify Integrity (Original vs Reconstructed)", command=verify_files, width=35)
btn3.pack(pady=10)

label = tk.Label(
    frame,
    text=f"Parameters: K={K} data, M={M} total → tolerate up to {tolerated_loss} missing chunks",
    fg="blue"
)
label.pack(pady=10)

root.mainloop()
