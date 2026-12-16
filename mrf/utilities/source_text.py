"""Reading a call out of source text without a grammar for the language.

Two readers work by name rather than by parse tree: the Node reader, which has
no JavaScript parser (ADR-0003 keeps the Java one), and the Spring Security
reader, whose evidence is a chain of calls on a builder that a Java parse tree
represents as nested method invocations with no cheaper shape than the text.
Both need the same small thing - the arguments of a call whose opening bracket
was already found - so it lives here, with no technology in it.
"""


def call_arguments(content: str, start: int) -> list[str]:
    """Split the arguments of a call whose opening bracket was consumed.

    Args:
        content (str): Content of the source
        start (int): Index just behind the opening bracket of the call

    Returns:
        [str]: The arguments at the call's own bracket level
    """
    arguments: list[str] = []
    current: list[str] = []
    # The brackets of an argument - an array of key-certificate pairs, an
    # object, a lambda - are counted, so that a comma inside one does not
    # end it.
    depth = 0
    for character in content[start:]:
        if character in "([{":
            depth += 1
        elif character in ")]}":
            if depth == 0:
                break
            depth -= 1
        if character == "," and depth == 0:
            arguments.append("".join(current))
            current = []
            continue
        current.append(character)
    arguments.append("".join(current))
    return arguments


def call_end(content: str, start: int) -> int:
    """Return the index of the bracket that closes a call.

    Args:
        content (str): Content of the source
        start (int): Index just behind the opening bracket of the call

    Returns:
        int: Index of the closing bracket, or the length of the content where
        the call is never closed
    """
    depth = 0
    for index in range(start, len(content)):
        character = content[index]
        if character in "([{":
            depth += 1
        elif character in ")]}":
            if depth == 0:
                return index
            depth -= 1
    return len(content)


def statement_end(content: str, start: int) -> int:
    """Return the index of the semicolon that ends the statement at ``start``.

    Brackets are counted, so a semicolon inside a lambda body does not end
    the statement around it.

    Args:
        content (str): Content of the source
        start (int): Index inside the statement

    Returns:
        int: Index of the semicolon, or the length of the content
    """
    depth = 0
    for index in range(start, len(content)):
        character = content[index]
        if character in "([{":
            depth += 1
        elif character in ")]}":
            depth = max(0, depth - 1)
        elif character == ";" and depth == 0:
            return index
    return len(content)
