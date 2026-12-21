# Exact section references

A heading is a label, not an address. Two sections can share a breadcrumb.
Search can opt in to a source reference: a versioned start line and a
fingerprint of the relative path and original document bytes. Pass it back
with the hit's path. No session state or server-issued credentials are needed.

Reads accept only paths currently in the index, under the configured root.
They verify current bytes and the indexed section boundary before returning
that raw source slice. Changed files (even when line numbers stay the same),
deleted or excluded files, and unknown references require a fresh search.
References are not authorization tokens. Legacy heading reads and default
search output are unchanged.

Acceptance: a search for the second identical heading opens the second source
range, including its heading. A same-size edit with restored mtime must not
return different text under an old reference. Exercise both CLI JSON and
stdio, and reproduce on pip's real changelog.
