import math
import threading
import time

import pandas as pd
import streamlit as st

from scraper_backend import run_in_thread


st.set_page_config(
    page_title="MapLead Studio",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded",
)

ITEMS_PER_PAGE = 20


def initialize_state():
    if 'shared_state' not in st.session_state:
        st.session_state.shared_state = {
            'is_scraping': False,
            'done': False,
            'results': [],
            'target': 0,
            'query': '',
        }
    else:
        st.session_state.shared_state.setdefault('target', 0)
        st.session_state.shared_state.setdefault('query', '')
    if 'current_page' not in st.session_state:
        st.session_state.current_page = 1


def start_scraper(search_query, num_results):
    shared_state = {
        'is_scraping': True,
        'done': False,
        'results': [],
        'target': int(num_results),
        'query': search_query,
    }
    st.session_state.shared_state = shared_state
    st.session_state.current_page = 1
    threading.Thread(
        target=run_in_thread,
        args=(search_query, int(num_results), shared_state),
        daemon=True,
    ).start()


def inject_styles():
    st.markdown(
        """
        <style>
        :root{--navy:#102a43;--blue:#176b87;--teal:#20a39e;--muted:#62788e;--line:#dfebf5}
        .stApp{background:linear-gradient(180deg,#f3f8fd 0%,#fff 40%)}
        .block-container{max-width:1240px;padding-top:1.8rem;padding-bottom:3rem}
        [data-testid="stSidebar"]{background:linear-gradient(180deg,#eaf3fb,#f7fafd);border-right:1px solid #dce8f3}
        [data-testid="stSidebar"] .block-container{padding-top:1.5rem}
        .hero{position:relative;overflow:hidden;padding:2.2rem 2.35rem;border-radius:24px;color:#fff;background:linear-gradient(120deg,#102a43,#176b87 58%,#20a39e);box-shadow:0 20px 48px rgba(16,42,67,.17);margin-bottom:1.4rem}
        .hero:after{content:"";position:absolute;width:270px;height:270px;border-radius:50%;right:-75px;top:-125px;background:rgba(255,255,255,.09)}
        .hero small{font-weight:750;letter-spacing:.15em;text-transform:uppercase;opacity:.8}.hero h1{font-size:clamp(2rem,4vw,3.3rem);line-height:1.04;margin:.35rem 0 .55rem}.hero p{max-width:770px;font-size:1.05rem;line-height:1.55;margin:0;opacity:.9}
        .section-label{font-size:.72rem;font-weight:750;letter-spacing:.12em;text-transform:uppercase;color:#176b87;margin-bottom:.15rem}
        div[data-testid="stMetric"]{background:rgba(255,255,255,.94);border:1px solid var(--line);padding:1rem 1.05rem;border-radius:16px;box-shadow:0 8px 24px rgba(16,42,67,.055)}
        div[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:15px;overflow:hidden}
        .steps{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;margin:1.15rem 0}.step{display:flex;gap:.8rem;background:#fff;border:1px solid var(--line);border-radius:16px;padding:1.05rem;box-shadow:0 8px 22px rgba(16,42,67,.05)}.step-number{display:grid;place-items:center;flex:0 0 2rem;height:2rem;border-radius:50%;background:#176b87;color:#fff;font-weight:700}.step strong{display:block;color:#102a43;margin:.05rem 0 .2rem}.step span{display:block;color:#62788e;font-size:.88rem;line-height:1.4}
        .scraping-status{display:flex;align-items:center;gap:.6rem;margin:.85rem 0 .15rem;color:#176b87;font-size:1rem;font-weight:650}.scraping-wheel{width:1rem;height:1rem;border:2px solid rgba(23,107,135,.22);border-top-color:#176b87;border-radius:50%;animation:scraping-spin .75s linear infinite}@keyframes scraping-spin{to{transform:rotate(360deg)}}.scraping-note{color:#62788e;font-size:.84rem;margin:0 0 .65rem 1.6rem}
        .result-title{margin-bottom:.15rem}.stButton>button,.stDownloadButton>button,.stLinkButton>a{border-radius:10px;min-height:2.7rem;font-weight:650}footer{visibility:hidden}
        @media(max-width:800px){.steps{grid-template-columns:1fr}.hero{padding:1.6rem}}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(shared):
    with st.sidebar:
        st.markdown('<div class="section-label">Search configuration</div>', unsafe_allow_html=True)
        st.caption('Add a business category and location for focused results.')

        with st.form('search_form', enter_to_submit=False):
            query = st.text_input(
                'Search query',
                placeholder='e.g., software houses in Islamabad',
                disabled=shared['is_scraping'],
                help='Include both what you need and where you want to search.',
            )
            limit = st.number_input(
                'Maximum leads',
                min_value=1,
                max_value=1000,
                value=50,
                step=10,
                disabled=shared['is_scraping'],
                help='Google Maps may return fewer listings than requested.',
            )
            submit_label = '⏳ Collecting leads…' if shared['is_scraping'] else 'Start scraping'
            submitted = st.form_submit_button(
                submit_label,
                type='primary',
                use_container_width=True,
                disabled=shared['is_scraping'],
            )

        st.divider()
        st.caption('Keep this page open while scraping. New results appear automatically.')
    return submitted, query.strip(), int(limit)


def render_metrics(shared, results):
    valid = results if not results or 'error' not in results[0] else []
    values = [shared.get('target') or '—', len(valid)]
    labels = ['Target leads', 'Leads collected']
    for column, label, value in zip(st.columns(2), labels, values):
        column.metric(label, value)
    return valid


def render_status(shared, results, valid_results):
    if shared['is_scraping']:
        target = shared.get('target', 0)
        progress = min(len(valid_results) / target, 1.0) if target else 0.0
        st.markdown(
            '<div class="scraping-status"><span class="scraping-wheel"></span><span>Scraping…</span></div>'
            '<div class="scraping-note">Please keep this page open while Google Maps data is being collected.</div>',
            unsafe_allow_html=True,
        )
        st.progress(progress, text=f"Collecting leads — {len(valid_results)} of up to {target}")
    elif shared['done']:
        if results and 'error' in results[0]:
            st.error(results[0]['error'])
        elif valid_results:
            st.success(f"Scraping complete — {len(valid_results)} leads are ready to review.")
        else:
            st.warning('No leads were found. Try a broader business category or location.')


def render_welcome():
    st.markdown(
        """
        <div class="steps">
          <div class="step"><div class="step-number">1</div><div><strong>Describe your search</strong><span>Enter a business type and location in the sidebar.</span></div></div>
          <div class="step"><div class="step-number">2</div><div><strong>Collect your leads</strong><span>Start the scraper and watch results arrive automatically.</span></div></div>
          <div class="step"><div class="step-number">3</div><div><strong>Review and export</strong><span>Explore details and download the complete CSV file.</span></div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_results(shared, results):
    if not results:
        return
    total = len(results)
    total_pages = max(1, math.ceil(total / ITEMS_PER_PAGE))
    st.session_state.current_page = min(max(1, st.session_state.current_page), total_pages)
    start = (st.session_state.current_page - 1) * ITEMS_PER_PAGE
    end = min(start + ITEMS_PER_PAGE, total)
    page_data = results[start:end]

    heading, export = st.columns([3, 1])
    with heading:
        st.markdown('<h2 class="result-title">Your lead workspace</h2>', unsafe_allow_html=True)
        st.caption(f"{shared.get('query') or 'Google Maps search'} · Showing {start + 1}–{end} of {total}")
    with export:
        csv_data = pd.DataFrame(results).to_csv(index=False).encode('utf-8-sig')
        st.download_button('Download CSV', csv_data, 'google_maps_leads.csv', 'text/csv', type='primary', use_container_width=True)

    table_tab, details_tab = st.tabs(['Lead table', 'Business details'])
    with table_tab:
        st.dataframe(
            pd.DataFrame(page_data),
            use_container_width=True,
            hide_index=True,
            column_config={
                'Business Name': st.column_config.TextColumn('Business', width='medium'),
                'Phone Number': st.column_config.TextColumn('Phone'),
                'Timings': st.column_config.TextColumn('Business hours', width='large'),
                'Website': st.column_config.LinkColumn('Website', display_text='Visit website'),
                'Maps URL': st.column_config.LinkColumn('Google Maps', display_text='Open in Maps'),
            },
        )
    with details_tab:
        st.caption('Expand a business to review its contact information, hours, and links.')
        for lead in page_data:
            with st.expander(f"📍 {lead.get('Business Name') or 'Unnamed business'}"):
                information, actions = st.columns([3, 1])
                with information:
                    st.markdown(f"**Phone:** {lead.get('Phone Number', 'Not Available')}")
                    timing = lead.get('Timings', 'Not Available')
                    if timing == 'Not Available':
                        st.caption('Business hours are not available for this listing.')
                    else:
                        for item in timing.split(' | '):
                            st.markdown(f'- {item}')
                with actions:
                    website = lead.get('Website')
                    if website and website != 'Not Available':
                        st.link_button('Visit website', website, use_container_width=True)
                    if lead.get('Maps URL'):
                        st.link_button('Open in Maps', lead['Maps URL'], use_container_width=True)

    previous, page_label, next_page = st.columns([1, 2, 1])
    if previous.button('← Previous', disabled=st.session_state.current_page <= 1, use_container_width=True):
        st.session_state.current_page -= 1
        st.rerun()
    page_label.markdown(f"<div style='text-align:center;padding:.75rem;color:#62788e'>Page <b>{st.session_state.current_page}</b> of {total_pages}</div>", unsafe_allow_html=True)
    if next_page.button('Next →', disabled=st.session_state.current_page >= total_pages, use_container_width=True):
        st.session_state.current_page += 1
        st.rerun()


def main():
    initialize_state()
    inject_styles()
    shared = st.session_state.shared_state

    st.markdown(
        '<div class="hero"><h1>Google Map Leads Scraper</h1><p>Turn a Google Maps search into a clean, reviewable lead list with contact details, business hours, websites, and direct map links.</p></div>',
        unsafe_allow_html=True,
    )

    submitted, query, limit = render_sidebar(shared)
    if submitted and query:
        start_scraper(query, limit)
        st.rerun()

    shared = st.session_state.shared_state
    results = shared['results']
    valid_results = render_metrics(shared, results)
    render_status(shared, results, valid_results)

    if not results and not shared['is_scraping'] and not shared['done']:
        render_welcome()
    if valid_results:
        render_results(shared, valid_results)

    if shared['is_scraping']:
        time.sleep(1.5)
        st.rerun()


if __name__ == '__main__':
    main()
