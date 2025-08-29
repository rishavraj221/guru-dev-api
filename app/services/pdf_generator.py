from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from typing import List, Dict, Any
from datetime import datetime
import io
import logging

logger = logging.getLogger(__name__)

class PDFGenerator:
    """Service for generating beautiful PDF question papers in university format"""
    
    def __init__(self):
        self.page_width, self.page_height = A4
        self.margin = 0.75 * inch
        self.content_width = self.page_width - (2 * self.margin)
        
        # Define custom styles
        self.styles = getSampleStyleSheet()
        logger.info(f"Initial styles available: {list(self.styles.byName.keys())}")
        self._setup_custom_styles()
        logger.info(f"After setup, styles available: {list(self.styles.byName.keys())}")
    
    def _setup_custom_styles(self):
        """Setup custom paragraph styles for the question paper"""
        
        try:
            # Title style
            self.styles.add(ParagraphStyle(
                name='PaperTitle',
                parent=self.styles.byName['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=TA_CENTER,
                textColor=HexColor('#1a365d'),
                fontName='Helvetica-Bold'
            ))
            
            # Header style
            self.styles.add(ParagraphStyle(
                name='PaperHeader',
                parent=self.styles.byName['Heading2'],
                fontSize=14,
                spaceAfter=20,
                alignment=TA_CENTER,
                textColor=HexColor('#2d3748'),
                fontName='Helvetica-Bold'
            ))
            
            # Question number style
            self.styles.add(ParagraphStyle(
                name='QuestionNumber',
                parent=self.styles.byName['Normal'],
                fontSize=12,
                spaceAfter=5,
                spaceBefore=15,
                textColor=HexColor('#e53e3e'),
                fontName='Helvetica-Bold'
            ))
            
            # Question content style
            self.styles.add(ParagraphStyle(
                name='QuestionContent',
                parent=self.styles.byName['Normal'],
                fontSize=11,
                spaceAfter=10,
                alignment=TA_JUSTIFY,
                textColor=HexColor('#2d3748'),
                fontName='Helvetica',
                leftIndent=20
            ))
            
            # Instructions style
            self.styles.add(ParagraphStyle(
                name='Instructions',
                fontSize=10,
                spaceAfter=15,
                alignment=TA_LEFT,
                textColor=HexColor('#4a5568'),
                fontName='Helvetica',
                backColor=HexColor('#f7fafc'),
                borderWidth=1,
                borderColor=HexColor('#e2e8f0'),
                borderPadding=10
            ))
            
            logger.info("Custom styles setup completed successfully")
            
        except Exception as e:
            logger.error(f"Error setting up custom styles: {e}")
            raise Exception(f"Failed to setup PDF styles: {str(e)}")
    
    def _format_text_with_proper_spacing(self, text: str) -> str:
        """Format text to ensure proper spacing and newlines are preserved"""
        
        if not text:
            return ""
        
        # Replace multiple newlines with proper HTML spacing
        # First, normalize newlines
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        
        # Split by newlines and filter out empty lines
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        # Join with proper HTML spacing
        formatted_text = "<br/><br/>".join(lines)
        
        # Add extra spacing for better readability
        if formatted_text:
            formatted_text += "<br/><br/>"
        
        return formatted_text
    
    def _verify_styles_exist(self):
        """Verify that all required styles exist in the stylesheet"""
        required_styles = ['PaperTitle', 'PaperHeader', 'QuestionNumber', 'QuestionContent', 'Instructions']
        missing_styles = []
        
        for style_name in required_styles:
            if style_name not in self.styles.byName:
                missing_styles.append(style_name)
        
        if missing_styles:
            logger.warning(f"Missing styles: {missing_styles}")
            logger.info(f"Available styles: {list(self.styles.byName.keys())}")
            return False
        
        logger.info("All required styles are available")
        return True
    
    def generate_question_paper_pdf(
        self, 
        paper_data: Dict[str, Any], 
        questions: List[Dict[str, Any]],
        student_name: str = "Student"
    ) -> bytes:
        """Generate a beautiful PDF question paper"""
        
        try:
            # Verify styles exist
            if not self._verify_styles_exist():
                logger.error("Required styles are missing from stylesheet")
                raise Exception("PDF styles not properly configured")
            
            # Create PDF buffer
            buffer = io.BytesIO()
            
            # Create PDF document
            doc = SimpleDocTemplate(
                buffer,
                pagesize=A4,
                rightMargin=self.margin,
                leftMargin=self.margin,
                topMargin=self.margin,
                bottomMargin=self.margin
            )
            
            # Build PDF content
            story = []
            
            # Add header
            story.extend(self._create_header(paper_data, student_name))
            
            # Add instructions
            story.extend(self._create_instructions(paper_data))
            
            # Add questions
            story.extend(self._create_questions(questions))
            
            # Add footer
            story.extend(self._create_footer(paper_data))
            
            # Build PDF
            doc.build(story)
            
            # Get PDF bytes
            pdf_bytes = buffer.getvalue()
            buffer.close()
            
            logger.info(f"Successfully generated PDF for paper {paper_data.get('id', 'unknown')}")
            return pdf_bytes
            
        except Exception as e:
            logger.error(f"Error generating PDF: {e}")
            raise Exception(f"Failed to generate PDF: {str(e)}")
    
    def _create_header(self, paper_data: Dict[str, Any], student_name: str) -> List:
        """Create the paper header section"""
        
        header_elements = []
        
        # Paper title
        title = Paragraph("Daily Practice Paper", self.styles.byName['PaperTitle'])
        header_elements.append(title)
        
        # Paper details
        paper_info = [
            ["Student Name:", student_name],
            ["Date:", paper_data.get('date', 'N/A').strftime('%B %d, %Y') if hasattr(paper_data.get('date'), 'strftime') else str(paper_data.get('date', 'N/A'))],
            ["Total Questions:", str(len(paper_data.get('questions', [])))],
            ["Estimated Time:", f"{paper_data.get('estimated_time_hours', 0):.1f} hours"],
            ["Total Points:", str(paper_data.get('total_points', 0))]
        ]
        
        # Add topic distribution if available
        if paper_data.get('topic_distribution'):
            topics = ", ".join([f"{topic} ({count})" for topic, count in paper_data['topic_distribution'].items()])
            paper_info.append(["Topics Covered:", topics])
        
        # Create table for paper info
        info_table = Table(paper_info, colWidths=[2*inch, 4*inch])
        info_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#4a5568')),
            ('TEXTCOLOR', (1, 0), (1, -1), HexColor('#2d3748')),
            ('GRID', (0, 0), (-1, -1), 1, HexColor('#e2e8f0')),
            ('BACKGROUND', (0, 0), (0, -1), HexColor('#f7fafc')),
            ('ROWBACKGROUNDS', (0, 0), (-1, -1), [HexColor('#ffffff'), HexColor('#f8f9fa')])
        ]))
        
        header_elements.append(info_table)
        header_elements.append(Spacer(1, 25))  # Increased spacing after table
        
        return header_elements
    
    def _create_instructions(self, paper_data: Dict[str, Any]) -> List:
        """Create the instructions section"""
        
        instructions_elements = []
        
        # Instructions title
        instructions_title = Paragraph("Instructions", self.styles.byName['PaperHeader'])
        instructions_elements.append(instructions_title)
        
        # Instructions content
        instructions_text = """
        <b>General Instructions:</b><br/><br/>
        • Read each question carefully before attempting to answer<br/><br/>
        • All questions are compulsory<br/><br/>
        • Show your work and reasoning clearly<br/><br/>
        • Time yourself appropriately for each question<br/><br/>
        • Use the space provided for your solutions<br/><br/>
        • Ensure your answers are clear and well-structured
        """
        
        instructions_para = Paragraph(instructions_text, self.styles.byName['Instructions'])
        instructions_elements.append(instructions_para)
        
        # Add specific instructions based on paper data
        if paper_data.get('focus_topics'):
            focus_text = f"<b>Focus Areas:</b> This paper emphasizes: {', '.join(paper_data['focus_topics'])}"
            focus_para = Paragraph(focus_text, self.styles.byName['Instructions'])
            instructions_elements.append(focus_para)
            instructions_elements.append(Spacer(1, 10))  # Add space after focus topics
        
        if paper_data.get('revision_topics'):
            revision_text = f"<b>Revision Topics:</b> Review and practice: {', '.join(paper_data['revision_topics'])}"
            revision_para = Paragraph(revision_text, self.styles.byName['Instructions'])
            instructions_elements.append(revision_para)
            instructions_elements.append(Spacer(1, 10))  # Add space after revision topics
        
        instructions_elements.append(Spacer(1, 20))
        
        return instructions_elements
    
    def _create_questions(self, questions: List[Dict[str, Any]]) -> List:
        """Create the questions section"""
        
        questions_elements = []
        
        # Questions title
        questions_title = Paragraph("Questions", self.styles.byName['PaperHeader'])
        questions_elements.append(questions_title)
        
        # Add each question
        for i, question in enumerate(questions, 1):
            question_elements = []
            
            # Question number and header
            question_header = f"Question {i} ({question.get('points', 0)} points)"
            if question.get('difficulty'):
                question_header += f" - {question['difficulty']} Level"
            if question.get('topic'):
                question_header += f" - {question['topic']}"
            
            question_number = Paragraph(question_header, self.styles.byName['QuestionNumber'])
            question_elements.append(question_number)
            
            # Question content with proper spacing
            question_content = question.get('content', 'No content available')
            # Format content with proper spacing
            formatted_content = self._format_text_with_proper_spacing(question_content)
            content_para = Paragraph(formatted_content, self.styles.byName['QuestionContent'])
            question_elements.append(content_para)
            
            # Question metadata
            metadata = []
            if question.get('expected_time_minutes'):
                metadata.append(f"Expected Time: {question['expected_time_minutes']} minutes")
            if question.get('question_type'):
                metadata.append(f"Type: {question['question_type']}")
            
            if metadata:
                metadata_text = " | ".join(metadata)
                metadata_para = Paragraph(f"<i>{metadata_text}</i>", self.styles.byName['QuestionContent'])
                question_elements.append(metadata_para)
                question_elements.append(Spacer(1, 10))  # Add space after metadata
            
            # Add space for answer
            answer_space = Paragraph("Answer:", self.styles.byName['QuestionNumber'])
            question_elements.append(answer_space)
            
            # Add blank lines for answer using Spacer instead of <br/>
            question_elements.append(Spacer(1, 5))  # Small space after "Answer:"
            
            # Add more substantial space for answer writing
            for _ in range(6):  # 6 blank lines for answer space
                question_elements.append(Spacer(1, 15))  # 15 points spacing between lines
            
            questions_elements.extend(question_elements)
            
            # Add page break for every 3 questions (except last)
            if i % 3 == 0 and i < len(questions):
                questions_elements.append(PageBreak())
        
        return questions_elements
    
    def _create_footer(self, paper_data: Dict[str, Any]) -> List:
        """Create the paper footer"""
        
        footer_elements = []
        
        # Add some space
        footer_elements.append(Spacer(1, 30))
        
        # Footer line
        footer_line = Paragraph("_" * 80, self.styles.byName['QuestionContent'])
        footer_elements.append(footer_line)
        
        # Footer text
        footer_text = f"""
        <b>Paper Summary:</b><br/><br/>
        • Total Questions: {len(paper_data.get('questions', []))}<br/><br/>
        • Estimated Completion Time: {paper_data.get('estimated_time_hours', 0):.1f} hours<br/><br/>
        • Total Points: {paper_data.get('total_points', 0)}<br/><br/>
        • Generated on: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}
        """
        
        footer_para = Paragraph(footer_text, self.styles.byName['Instructions'])
        footer_elements.append(footer_para)
        
        return footer_elements
    
    def add_watermark(self, pdf_bytes: bytes, watermark_text: str = "GURU DSA") -> bytes:
        """Add a watermark to the PDF"""
        
        try:
            # Create a new PDF with watermark
            input_buffer = io.BytesIO(pdf_bytes)
            output_buffer = io.BytesIO()
            
            # Read the original PDF
            from reportlab.pdfbase import pdfreader
            reader = pdfreader.PdfReader(input_buffer)
            writer = pdfreader.PdfWriter()
            
            # Add watermark to each page
            for page_num in range(len(reader.pages)):
                page = reader.pages[page_num]
                
                # Create watermark canvas
                watermark_canvas = canvas.Canvas(output_buffer, pagesize=A4)
                watermark_canvas.setFont("Helvetica", 48)
                watermark_canvas.setFillAlpha(0.1)  # Very transparent
                watermark_canvas.setFillColor(HexColor('#718096'))
                
                # Position watermark in center
                watermark_canvas.drawCentredString(
                    self.page_width / 2,
                    self.page_height / 2,
                    watermark_text
                )
                
                watermark_canvas.save()
                
                # Merge watermark with page
                page.merge_page(watermark_canvas.getPage(0))
                writer.add_page(page)
            
            # Write final PDF
            writer.write(output_buffer)
            final_pdf = output_buffer.getvalue()
            
            input_buffer.close()
            output_buffer.close()
            
            return final_pdf
            
        except Exception as e:
            logger.warning(f"Watermark addition failed: {e}, returning original PDF")
            return pdf_bytes
