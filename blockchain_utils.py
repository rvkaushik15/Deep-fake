import json
import os
import hashlib
from datetime import datetime
from Crypto.Signature import pkcs1_15
from Crypto.Hash import SHA256
from Crypto.PublicKey import RSA
from aes_utils import encrypt_text

LOG_FILE = "blockchain_log.json"
PRIVATE_KEY_FILE = "private.pem"
PUBLIC_KEY_FILE = "public.pem"

# =================== Signature Helpers ===================

def sign_block(block_data):
    """
    Sign block data (excluding current_hash) using RSA private key.
    """
    private_key = RSA.import_key(open(PRIVATE_KEY_FILE).read())
    filtered_data = {k: block_data[k] for k in block_data if k != "current_hash"}
    block_string = json.dumps(filtered_data, sort_keys=True).encode()
    block_hash = SHA256.new(block_string)
    signature = pkcs1_15.new(private_key).sign(block_hash)
    return signature.hex()

def verify_signature(block):
    """
    Verifies RSA digital signature of a block using public key.
    """
    try:
        signature = bytes.fromhex(block["signature"])
        public_key = RSA.import_key(open(PUBLIC_KEY_FILE).read())

        # Prepare block data for hash (exclude current_hash and signature)
        filtered_data = {k: block[k] for k in block if k not in ["current_hash", "signature"]}
        block_string = json.dumps(filtered_data, sort_keys=True).encode()
        block_hash = SHA256.new(block_string)

        pkcs1_15.new(public_key).verify(block_hash, signature)
        return True
    except Exception as e:
        return False

# =================== Core Blockchain Functions ===================

def generate_hash(block_data):
    """
    Generate SHA-256 hash for the block dictionary (excluding current_hash).
    """
    filtered_data = {k: block_data[k] for k in block_data if k != "current_hash"}
    block_string = json.dumps(filtered_data, sort_keys=True).encode()
    return hashlib.sha256(block_string).hexdigest()
from aes_utils import encrypt_text  # already imported

def append_to_chain(video_result, audio_result, frame_hash=None, audio_hash=None):
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            try:
                chain = json.load(f)
            except json.JSONDecodeError:
                chain = []
    else:
        chain = []

    previous_hash = chain[-1]["current_hash"] if chain else "0"

    # Encrypt sensitive fields only
    block = {
        "index": len(chain) + 1,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "video_result": encrypt_text(video_result),
        "audio_result": encrypt_text(audio_result),
        "frame_hash": encrypt_text(frame_hash) if frame_hash else None,
        "audio_hash": encrypt_text(audio_hash) if audio_hash else None,
        "previous_hash": previous_hash
    }

    block["signature"] = sign_block(block)
    block["current_hash"] = generate_hash(block)

    chain.append(block)

    with open(LOG_FILE, "w") as f:
        json.dump(chain, f, indent=4)


def verify_chain():
    """
    Verifies blockchain log integrity and digital signatures.
    Skips signature check if the block is from before signature support was added.
    """
    if not os.path.exists(LOG_FILE):
        return "❌ Blockchain log not found."

    with open(LOG_FILE, "r") as f:
        try:
            chain = json.load(f)
        except json.JSONDecodeError:
            return "❌ Blockchain log is corrupted or unreadable."

    for i in range(1, len(chain)):
        current = chain[i]
        previous = chain[i - 1]

        # Required keys for hash linking
        for key in ["current_hash", "previous_hash"]:
            if key not in current or key not in previous:
                return f"❌ Block {i+1} missing key: {key}"

        # Check hash linkage
        if current["previous_hash"] != previous["current_hash"]:
            return f"❌ Tampering detected at block {i+1}: Previous hash mismatch."

        # Verify current hash
        computed_hash = generate_hash(current)
        if current["current_hash"] != computed_hash:
            return f"❌ Tampering detected at block {i+1}: Hash mismatch."

        # Signature check (only if present)
        if "signature" in current:
            if not verify_signature(current):
                return f"❌ Tampering detected at block {i+1}: Signature invalid."
        else:
            print(f"⚠️ Block {i+1} has no signature. Skipping signature verification.")

    return "✅ Blockchain is valid. All logs and signatures are intact (where available)."


def load_chain():
    """
    Loads the blockchain as a Python list.
    """
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            return json.load(f)
    return []

from aes_utils import decrypt_text

def get_all_logs():
    if not os.path.exists(LOG_FILE):
        return []

    with open(LOG_FILE, 'r') as f:
        chain = json.load(f)

    decrypted_chain = []
    for block in chain:
        decrypted_block = block.copy()
        try:
            decrypted_block["video_result"] = decrypt_text(block["video_result"])
            decrypted_block["audio_result"] = decrypt_text(block["audio_result"])
            decrypted_block["frame_hash"] = decrypt_text(block["frame_hash"]) if block.get("frame_hash") else None
            decrypted_block["audio_hash"] = decrypt_text(block["audio_hash"]) if block.get("audio_hash") else None
        except Exception as e:
            decrypted_block["video_result"] = "❌ Decryption Error"
            decrypted_block["audio_result"] = "❌ Decryption Error"
        decrypted_chain.append(decrypted_block)

    return decrypted_chain


def get_file_hash(filepath):
    """
    Computes SHA-256 hash of a file (image, audio, video).
    """
    with open(filepath, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()