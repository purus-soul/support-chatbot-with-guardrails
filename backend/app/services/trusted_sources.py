"""
Trusted source registry.

The hashes in this file are the approved SHA-256 fingerprints
of the original TechStore sample knowledge-base documents.

Do not automatically regenerate these hashes during ingestion.
Changing an approved document requires an intentional review
and an explicit update to this registry.
"""

TRUSTED_SOURCE_HASHES = {
    "company_info.txt": (
        "E0BEC09D3B35326E73CC8AC13FE621A3"
        "6CC9340A683F537A67D7466CE3A9C867"
    ),
    "customer_support.txt": (
        "6AD561C7AA4B72B2702696F67F9005C"
        "1D56E3E4BADB3E0F3D177695F285E80CD"
    ),
    "order_tracking.txt": (
        "25DE0EB9D59631A66A096996962D9089"
        "B649F03BCE9C111B5FC0ED2183D8B320"
    ),
    "payment_policy.txt": (
        "DE44C3D0CE2A0BFCA3ACEA14CDAC7C96"
        "658572AEC9ACAEA5E0E5470D85A04C1E"
    ),
    "refund_policy.txt": (
        "43C9EE65081631646AC34FA88A74FAB7"
        "E1EA12CCA98E690AF51474B2895D551F"
    ),
    "returns_policy.txt": (
        "1FC006E425033AB6F0CEEF24C90DC0C7"
        "2C15A23ADC37F9EC0E988DB4A80A4AEC"
    ),
    "shipping_policy.txt": (
        "4B1D20787DD02621117A20AEED952711"
        "507C88FFF3471C16585BBE93DA8054CD"
    ),
}