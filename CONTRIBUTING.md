# Contributing to Claude Mail Bridge

Thank you for considering contributing to Claude Mail Bridge!

## How to Contribute

### Reporting Issues

Found a bug or have a feature request?

1. Search existing issues to avoid duplicates
2. Create a new issue with a clear title
3. Include the following details:
   - Steps to reproduce
   - Expected vs actual behavior
   - Environment (OS, Python version, email provider)

### Code Contributions

1. Fork this repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'feat: add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Development Setup

See [DEVELOPMENT.md](./DEVELOPMENT.md) for detailed setup instructions.

### Quick Start

```bash
# Clone and setup
git clone https://github.com/your-repo/claude-mail-bridge.git
cd claude-mail-bridge
pip install -e ".[dev]"

# Run tests
pytest
```

## Code Style

Follow these guidelines when contributing:

- Use type hints for function signatures
- Keep lines under 100 characters
- Import order: standard library → third-party → local modules
- Write clear, descriptive commit messages

### Commit Messages

Use conventional commit format:

- `feat:` - New feature
- `fix:` - Bug fix
- `docs:` - Documentation changes
- `refactor:` - Code refactoring
- `test:` - Adding or updating tests

Example: `feat(email): add attachment support for user emails`

## Testing

```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_email_parser.py -v

# Run with coverage
pytest --cov=claude_mail_bridge
```

Ensure new features include tests. Changes without tests may not be accepted.

## Pull Request Guidelines

- Use a clear PR title describing the change
- Follow existing code style and patterns
- Add necessary tests
- Update relevant documentation
- Ensure all checks pass

## Code of Conduct

- Be respectful to other contributors
- Welcome questions from newcomers
- Focus on what is best for the community
- Constructive discussion is encouraged

## Getting Help

- Open an issue for questions
- Check [DEVELOPMENT.md](./DEVELOPMENT.md) for architecture details
- Join discussions to engage with the community

## Platform Testing

We currently support:
- **Email Providers**: QQ Mail (verified), others need community testing
- **Operating Systems**: Linux (verified), macOS and Windows need testing

If you test CMB on other platforms, please share your experience by opening an issue or discussion.
