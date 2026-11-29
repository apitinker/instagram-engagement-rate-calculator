# Instagram Engagement Calculator

**Get your free API key (250 free reads, no credit card): https://sociallens.dev/register**

A small Python CLI that calculates the average engagement rate of any public Instagram or TikTok profile from its latest posts. Powered by the [SocialLens API](https://sociallens.dev) (sociallens.dev).

## What it shows

- Engagement rate (%)
- Average likes per post
- Average comments per post
- Number of posts used in the calculation
- Follower count of the profile

Supported platforms: **Instagram** and **TikTok**.

## Install

Requires Python 3.8 or newer.

```bash
pip install -r requirements.txt
```

## Get a free API key

1. Create a free account at https://sociallens.dev/register (250 free reads, no credit card).
2. Confirm your email and create an API key.
3. Export the key as an environment variable:

```bash
export SOCIALLENS_API_KEY="your_key_here"
```

The key is only read from the environment. It is never written in the code.

## Usage

```bash
python engagement_calculator.py --username nasa --platform instagram
```

TikTok works the same way:

```bash
python engagement_calculator.py --username nasa --platform tiktok --limit 20
```

| Option | Required | Description |
| --- | --- | --- |
| `--username` | yes | Profile handle, with or without `@` |
| `--platform` | yes | `instagram` or `tiktok` |
| `--limit` | no | Use up to this many latest posts (1 to 50). The API returns one page of posts, so you may get fewer than you asked for |

Each run makes 2 API requests (one for the profile, one for the posts), so it uses 2 reads.

## Example output

```text
Profile:               @nasa (instagram)
Followers:             97,500,000
Posts used:            10
Posts period:          2026-11-07 to 2026-11-25
Avg likes per post:    290,578.5
Avg comments per post: 4,053.3
Engagement rate:       0.30%
```

The numbers above are illustrative. Run the command to get live data.

## How the engagement rate is calculated

```text
engagement rate (%) = (likes + comments of the counted posts) / followers / number of counted posts * 100
```

To keep the result honest:

- A post with hidden likes is skipped. It is never counted as 0 likes, and the tool tells you how many posts were skipped.
- A post with no comment count keeps its likes and counts as 0 comments. The tool tells you when this happens.
- Only Instagram and TikTok are supported, because those are the networks where likes and comments come exact for every post.

## Error messages

| Message | What it means |
| --- | --- |
| `only instagram and tiktok are supported` | You passed another platform |
| `check your SOCIALLENS_API_KEY` | The key is invalid (HTTP 401) |
| `no credits left, get more at https://sociallens.dev` | Your balance is empty (HTTP 402) |
| `try again later` | The data source is temporarily down (HTTP 503) |

## Learn more

- Guides and tutorials: https://sociallens.dev/blog
- API documentation: https://sociallens.dev/docs

## License

MIT. See [LICENSE](LICENSE).
