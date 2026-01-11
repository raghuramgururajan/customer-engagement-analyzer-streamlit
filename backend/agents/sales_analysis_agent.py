"""
LangGraph agent for sales conversation analysis.
"""

import json
import asyncio
from typing import Dict, Any, List, Optional
from loguru import logger

try:
    from langgraph.graph import StateGraph, END
    from langgraph.graph.message import add_messages
    from langchain_core.messages import HumanMessage, AIMessage
    from langchain_openai import ChatOpenAI
    LANGGRAPH_AVAILABLE = True
except ImportError:
    logger.warning("LangGraph libraries not available, using fallback implementation")
    LANGGRAPH_AVAILABLE = False

from backend.core.config import settings
from backend.models.schemas import SalesAnalysisResult, ActionableInsight, DeepgramAnalysis, SpeakerSegment, TopicDetection, IntentRecognition, EntityDetection, SentimentAnalysis, ParagraphSegment


class SalesAnalysisAgent:
    """LangGraph agent for analyzing sales conversations."""
    
    def __init__(self):
        self.llm = None
        self.graph = None
        
        if LANGGRAPH_AVAILABLE:
            try:
                # Initialize OpenAI LLM with optimized settings for faster processing
                self.llm = ChatOpenAI(
                    model=settings.openai_model,
                    temperature=settings.temperature,
                    api_key=settings.openai_api_key,
                    request_timeout=120,  # 2 minute timeout for API calls
                    max_retries=2,  # Reduce retries for faster failure
                    streaming=False  # Disable streaming for faster processing
                )
                
                # Build the analysis graph
                self.graph = self._build_analysis_graph()
                logger.info("LangGraph sales analysis agent initialized")
                
            except Exception as e:
                logger.error(f"Failed to initialize LangGraph agent: {str(e)}")
                self.llm = None
                self.graph = None
    
    def _build_analysis_graph(self):
        """Build the LangGraph analysis workflow."""
        if not LANGGRAPH_AVAILABLE:
            return None
        
        # Define analysis node
        def analyze_conversation_node(state):
            """Node that performs the sales conversation analysis."""
            
            analysis_prompt = self._get_analysis_prompt()
            
            # Create the full prompt with transcript
            full_prompt = f"{analysis_prompt}\n\nHere is the transcription for analysis:\n\n{state['transcript']}"
            
            # Get analysis from LLM
            response = self.llm.invoke([HumanMessage(content=full_prompt)])
            
            try:
                # Check if response content is empty or None
                if not response.content or response.content.strip() == "":
                    logger.error("LLM returned empty response")
                    raise ValueError("Empty response from LLM")
                
                # Extract JSON from response (handle markdown formatting)
                content = response.content.strip()
                
                # Try to find JSON in markdown code blocks
                if "```json" in content:
                    start = content.find("```json") + 7
                    end = content.find("```", start)
                    if end != -1:
                        content = content[start:end].strip()
                elif "```" in content:
                    start = content.find("```") + 3
                    end = content.find("```", start)
                    if end != -1:
                        content = content[start:end].strip()
                
                # Parse JSON response
                analysis_json = json.loads(content)
                
                # Validate and structure the response
                structured_result = self._structure_analysis_result(analysis_json)
                
                return {
                    "transcript": state["transcript"],
                    "analysis_result": structured_result,
                    "messages": state.get("messages", []) + [response]
                }
                
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"Failed to parse LLM response as JSON: {str(e)}")
                logger.error(f"LLM response content: {repr(response.content)}")
                # Return a fallback result
                return {
                    "transcript": state["transcript"],
                    "analysis_result": self._get_fallback_result(),
                    "messages": state.get("messages", []) + [response]
                }
        
        # Build the graph
        workflow = StateGraph(dict)
        workflow.add_node("analyze", analyze_conversation_node)
        workflow.set_entry_point("analyze")
        workflow.add_edge("analyze", END)
        
        return workflow.compile()
    
    def _get_analysis_prompt(self) -> str:
        """Get the sales conversation analysis prompt."""
        return """Analyze a customer conversation transcription. This could be a sales call, support call, or customer interaction. Generate a detailed and comprehensive report that includes:

- Sentiment Analysis: Evaluate the overall tone, mood, and emotional state throughout the conversation. Describe the sentiment even if it's neutral or informational.
- Key Phrases: Extract critical phrases that indicate interests, concerns, questions, or important topics discussed.
- Customer Pain Points: Identify specific issues, problems, or challenges expressed during the conversation.
- Agent Effectiveness Score: Provide a score out of 10 evaluating how well the agent/representative handled the conversation. Consider clarity, helpfulness, and professionalism. If no agent is present, score based on conversation quality.
- Sales Opportunities: Highlight any opportunities for upselling, cross-selling, or business development. If none exist, state that clearly.
- Competitor Mentions: Note if competitors were referenced and what was mentioned about them.
- Call Engagement: Analyze the engagement level - how interactive was the conversation, were questions asked, was there active participation?
- Recommendations: Offer specific, actionable advice for improving future similar conversations or addressing topics discussed.
- Actionable Insights: Provide clear next steps based on the conversation content, with responsibilities and timelines.

IMPORTANT: Try to provide meaningful analysis for EVERY field. Only use "No relevant information found" as a last resort when absolutely no information exists for that category. Be thorough and extract as much insight as possible from the conversation.

Structure your response as a JSON object with the following keys:
- sentiment_analysis (string: detailed sentiment description)
- key_phrases (array of strings: important phrases from the conversation)
- customer_pain_points (array of strings: issues or challenges mentioned)
- agent_effectiveness_score (string: score out of 10 with brief justification)
- sales_opportunities (array of strings: business opportunities identified)
- competitor_mentions (string: any competitor references and context)
- call_engagement (string: detailed engagement analysis)
- recommendations (string: specific advice and suggestions)
- actionable_insights (array of objects with action, assigned_to, and timeline)

The JSON must be valid, well-structured, and professional.

For actionable_insights, provide an array of objects with the following structure:
[
  {
    "action": "Describe specific actions that can be taken",
    "assigned_to": "Specify the individual or team responsible",
    "timeline": "Provide a timeframe or deadline"
  }
]"""
    
    def _structure_analysis_result(self, analysis_json: Dict[str, Any]) -> Dict[str, Any]:
        """Structure and validate the analysis result."""
        
        # Field mapping from LLM output to expected schema
        field_mapping = {
            "sentiment_analysis": ["sentiment_analysis", "overall_sentiment", "sentiment"],
            "key_phrases": ["key_phrases", "phrases", "important_phrases"],
            "customer_pain_points": ["customer_pain_points", "pain_points", "customer_issues"],
            "agent_effectiveness_score": ["agent_effectiveness_score", "effectiveness_score", "score"],
            "sales_opportunities": ["sales_opportunities", "opportunities", "upselling_opportunities"],
            "competitor_mentions": ["competitor_mentions", "competitors", "competitor_references"],
            "call_engagement": ["call_engagement", "engagement", "customer_engagement"],
            "recommendations": ["recommendations", "suggestions", "advice"],
            "actionable_insights": ["actionable_insights", "insights", "next_steps"]
        }
        
        structured_result = {}
        
        # Map fields from LLM output to expected schema
        for target_field, possible_sources in field_mapping.items():
            value = None
            for source_field in possible_sources:
                if source_field in analysis_json:
                    value = analysis_json[source_field]
                    break
            
            if value is not None:
                # Convert lists to strings for fields that should be strings
                if target_field in ["sentiment_analysis", "agent_effectiveness_score", "competitor_mentions", "call_engagement", "recommendations"]:
                    if isinstance(value, list):
                        structured_result[target_field] = "; ".join(str(item) for item in value)
                    else:
                        structured_result[target_field] = str(value)
                else:
                    structured_result[target_field] = value
            else:
                structured_result[target_field] = "No relevant information found"
        
        # Ensure key_phrases is a list
        if not isinstance(structured_result["key_phrases"], list):
            structured_result["key_phrases"] = ["No relevant information found"]
        
        # Ensure customer_pain_points is a list
        if not isinstance(structured_result["customer_pain_points"], list):
            structured_result["customer_pain_points"] = ["No relevant information found"]
        
        # Ensure sales_opportunities is a list
        if not isinstance(structured_result["sales_opportunities"], list):
            structured_result["sales_opportunities"] = ["No relevant information found"]
        
        # Ensure actionable_insights is properly structured
        if not isinstance(structured_result["actionable_insights"], list):
            structured_result["actionable_insights"] = []
        
        # Validate actionable insights structure
        validated_insights = []
        for insight in structured_result["actionable_insights"]:
            if isinstance(insight, dict) and all(key in insight for key in ["action", "assigned_to", "timeline"]):
                validated_insights.append(insight)
        
        if not validated_insights:
            validated_insights = [{
                "action": "Follow up with customer based on conversation analysis",
                "assigned_to": "Sales Agent",
                "timeline": "Within 24 hours"
            }]
        
        structured_result["actionable_insights"] = validated_insights
        
        return structured_result
    
    def _get_fallback_result(self) -> Dict[str, Any]:
        """Get a fallback analysis result when LLM parsing fails."""
        return {
            "sentiment_analysis": "Unable to analyze sentiment due to processing error",
            "key_phrases": ["Analysis unavailable"],
            "customer_pain_points": ["Unable to identify pain points"],
            "agent_effectiveness_score": "Unable to score due to processing error",
            "sales_opportunities": ["Analysis unavailable"],
            "competitor_mentions": "No competitor analysis available",
            "call_engagement": "Unable to analyze engagement",
            "recommendations": "Please retry analysis or contact support",
            "actionable_insights": [{
                "action": "Retry conversation analysis",
                "assigned_to": "System Administrator",
                "timeline": "Immediate"
            }]
        }
    
    def _chunk_transcript(self, transcript: str, max_chunk_size: int = 8000) -> List[str]:
        """
        Split transcript into chunks that fit within token limits.
        
        Args:
            transcript: The full transcript
            max_chunk_size: Maximum characters per chunk
            
        Returns:
            List of transcript chunks
        """
        if len(transcript) <= max_chunk_size:
            return [transcript]
        
        chunks = []
        sentences = transcript.split('. ')
        current_chunk = ""
        
        for sentence in sentences:
            if len(current_chunk + sentence) <= max_chunk_size:
                current_chunk += sentence + ". "
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence + ". "
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        logger.info(f"Split transcript into {len(chunks)} chunks")
        return chunks

    async def _analyze_chunked_conversation(self, transcript: str, deepgram_analysis: Optional[Dict[str, Any]] = None) -> SalesAnalysisResult:
        """
        Analyze a long conversation by chunking the transcript and combining results.
        
        Args:
            transcript: The full conversation transcript
            deepgram_analysis: Optional Deepgram analysis results
            
        Returns:
            Combined analysis results from all chunks
        """
        try:
            chunks = self._chunk_transcript(transcript)
            chunk_results = []
            
            # Analyze each chunk
            for i, chunk in enumerate(chunks):
                logger.info(f"Analyzing chunk {i+1}/{len(chunks)}")
                try:
                    if LANGGRAPH_AVAILABLE and self.graph:
                        initial_state = {
                            "transcript": chunk,
                            "analysis_result": {},
                            "messages": []
                        }
                        result = await asyncio.to_thread(self.graph.invoke, initial_state)
                        chunk_result = result["analysis_result"]
                    else:
                        # Fallback to direct OpenAI API call
                        chunk_result = await self._fallback_analysis(chunk)
                    
                    # Log what we got from this chunk
                    logger.info(f"Chunk {i+1} results - sales_opportunities: {chunk_result.get('sales_opportunities')}, agent_effectiveness_score: {chunk_result.get('agent_effectiveness_score')}")
                    chunk_results.append(chunk_result)
                    
                except Exception as e:
                    logger.error(f"Error analyzing chunk {i+1}: {str(e)}")
                    # Continue with other chunks
                    continue
            
            if not chunk_results:
                raise Exception("All chunks failed to analyze")
            
            # Combine results from all chunks
            combined = self._combine_chunk_results(chunk_results)
            logger.info(f"Combined results - sales_opportunities: {combined.sales_opportunities if hasattr(combined, 'sales_opportunities') else 'N/A'}, agent_effectiveness_score: {combined.agent_effectiveness_score if hasattr(combined, 'agent_effectiveness_score') else 'N/A'}")
            return combined
            
        except Exception as e:
            logger.error(f"Error in chunked analysis: {str(e)}")
            # Fallback to basic analysis
            return self._get_basic_analysis_result(transcript)

    def _enhance_transcript_with_deepgram(self, transcript: str, deepgram_analysis: Optional[Dict[str, Any]]) -> str:
        """
        Enhance transcript with Deepgram analysis insights.
        
        Args:
            transcript: Original transcript
            deepgram_analysis: Deepgram analysis results
            
        Returns:
            Enhanced transcript with additional context
        """
        if not deepgram_analysis:
            return transcript
        
        try:
            enhanced_parts = [transcript]
            
            # Add Deepgram sentiment analysis
            if "sentiment" in deepgram_analysis and deepgram_analysis["sentiment"]:
                sentiment = deepgram_analysis["sentiment"]
                if isinstance(sentiment, dict):
                    sentiment_text = f"\n\n[DEEPGRAM SENTIMENT] Overall sentiment: {sentiment.get('overall', 'neutral')}"
                    if sentiment.get('confidence'):
                        sentiment_text += f" (confidence: {sentiment['confidence']})"
                    enhanced_parts.append(sentiment_text)
            
            # Add Deepgram topics
            if "topics" in deepgram_analysis and deepgram_analysis["topics"]:
                topics = deepgram_analysis["topics"]
                if isinstance(topics, list) and topics:
                    topic_names = [topic.get("topic", "") for topic in topics if isinstance(topic, dict)]
                    if topic_names:
                        enhanced_parts.append(f"\n[DEEPGRAM TOPICS] Key topics discussed: {', '.join(topic_names)}")
            
            # Add Deepgram entities
            if "entities" in deepgram_analysis and deepgram_analysis["entities"]:
                entities = deepgram_analysis["entities"]
                if isinstance(entities, list) and entities:
                    entity_names = [entity.get("entity", "") for entity in entities if isinstance(entity, dict)]
                    if entity_names:
                        enhanced_parts.append(f"\n[DEEPGRAM ENTITIES] Key entities mentioned: {', '.join(entity_names)}")
            
            # Add Deepgram intents
            if "intents" in deepgram_analysis and deepgram_analysis["intents"]:
                intents = deepgram_analysis["intents"]
                if isinstance(intents, list) and intents:
                    intent_names = [intent.get("intent", "") for intent in intents if isinstance(intent, dict)]
                    if intent_names:
                        enhanced_parts.append(f"\n[DEEPGRAM INTENTS] Detected intents: {', '.join(intent_names)}")
            
            enhanced_transcript = "".join(enhanced_parts)
            logger.info(f"Enhanced transcript with Deepgram insights. Original: {len(transcript)} chars, Enhanced: {len(enhanced_transcript)} chars")
            return enhanced_transcript
            
        except Exception as e:
            logger.warning(f"Error enhancing transcript with Deepgram analysis: {str(e)}")
            return transcript

    def _get_basic_analysis_result(self, transcript: str) -> SalesAnalysisResult:
        """
        Get a basic analysis result when advanced analysis fails.
        
        Args:
            transcript: The conversation transcript
            
        Returns:
            Basic analysis result
        """
        from backend.models.schemas import ActionableInsight
        
        # Try to extract a basic effectiveness score from transcript length and content
        effectiveness_score = "5"  # Default moderate score
        
        if transcript and len(transcript) > 100:
            # Basic heuristics for effectiveness
            score_factors = 0
            if "?" in transcript:  # Questions indicate engagement
                score_factors += 1
            if "thank" in transcript.lower():  # Politeness
                score_factors += 1
            if "understand" in transcript.lower():  # Understanding
                score_factors += 1
            if "help" in transcript.lower():  # Helpfulness
                score_factors += 1
            if "solution" in transcript.lower():  # Solution-oriented
                score_factors += 1
            
            # Calculate score based on factors (0-5 factors = 3-8 score)
            effectiveness_score = str(min(8, max(3, 3 + score_factors)))
        
        return SalesAnalysisResult(
            sales_opportunities=["No relevant information found"],
            key_phrases=["No relevant information found"],
            actionable_insights=[ActionableInsight(
                action="No relevant information found",
                assigned_to="TBD",
                timeline="TBD"
            )],
            competitor_mentions="No relevant information found",
            recommendations="No relevant information found",
            customer_pain_points=["No relevant information found"],
            call_engagement="No relevant information found",
            sentiment_analysis="No relevant information found",
            agent_effectiveness_score=effectiveness_score
        )

    def _combine_chunk_results(self, chunk_results: List[Dict[str, Any]]) -> SalesAnalysisResult:
        """
        Combine analysis results from multiple chunks.
        
        Args:
            chunk_results: List of analysis results from each chunk
            
        Returns:
            Combined analysis result
        """
        try:
            # Initialize combined results with proper types
            combined = {
                "sales_opportunities": [],
                "key_phrases": [],
                "actionable_insights": [],
                "competitor_mentions": "",
                "recommendations": "",
                "customer_pain_points": [],
                "call_engagement": "",
                "sentiment_analysis": "",
                "agent_effectiveness_score": "0"
            }
            
            # Process each chunk result
            for idx, result in enumerate(chunk_results):
                if not isinstance(result, dict):
                    continue
                
                # Log what sentiment_analysis we got from this chunk
                logger.info(f"Chunk {idx} sentiment_analysis: {result.get('sentiment_analysis', 'NOT FOUND')}")
                
                # Handle list fields (strings only) - filter out placeholder text
                for key in ["sales_opportunities", "key_phrases", "customer_pain_points"]:
                    if key in result and isinstance(result[key], list):
                        # Only add strings to these lists, excluding placeholder text
                        for item in result[key]:
                            if isinstance(item, str) and "no relevant information" not in item.lower():
                                combined[key].append(item)
                
                # Handle actionable_insights separately (should be ActionableInsight objects)
                if "actionable_insights" in result and isinstance(result["actionable_insights"], list):
                    for item in result["actionable_insights"]:
                        if isinstance(item, dict):
                            # Convert dict to ActionableInsight if possible
                            try:
                                from backend.models.schemas import ActionableInsight
                                insight = ActionableInsight(**item)
                                combined["actionable_insights"].append(insight)
                            except:
                                # If conversion fails, create a simple insight
                                combined["actionable_insights"].append(ActionableInsight(
                                    action=str(item.get("action", "No action specified")),
                                    assigned_to=str(item.get("assigned_to", "TBD")),
                                    timeline=str(item.get("timeline", "TBD"))
                                ))
                        elif isinstance(item, str):
                            # Convert string to ActionableInsight
                            combined["actionable_insights"].append(ActionableInsight(
                                action=item,
                                assigned_to="TBD",
                                timeline="TBD"
                            ))
                
                # Handle string fields - concatenate with newlines
                for key in ["competitor_mentions", "recommendations", "call_engagement", "sentiment_analysis"]:
                    if key in result and result[key] and isinstance(result[key], str):
                        if combined[key]:
                            combined[key] += f"\n{result[key]}"
                        else:
                            combined[key] = result[key]
                
                # Handle effectiveness score - take the highest, skip placeholder text
                if "agent_effectiveness_score" in result and result["agent_effectiveness_score"]:
                    score_str = str(result["agent_effectiveness_score"])
                    if "no relevant information" not in score_str.lower():
                        try:
                            # Convert to float to handle decimals, then to int for final score
                            score = int(float(score_str))
                            current_score = int(float(combined["agent_effectiveness_score"])) if combined["agent_effectiveness_score"] and combined["agent_effectiveness_score"] != "0" else 0
                            combined["agent_effectiveness_score"] = str(max(current_score, score))
                        except:
                            pass
            
            # Clean up and deduplicate string lists with similarity matching
            for key in ["sales_opportunities", "key_phrases", "customer_pain_points"]:
                if combined[key]:
                    # Remove exact duplicates first
                    seen = set()
                    unique_items = [x for x in combined[key] if not (x in seen or seen.add(x))]
                    
                    # Remove similar items (fuzzy deduplication)
                    final_items = []
                    for item in unique_items:
                        is_similar = False
                        for existing in final_items:
                            # Check if items are similar (contain similar words)
                            item_words = set(item.lower().split())
                            existing_words = set(existing.lower().split())
                            similarity = len(item_words.intersection(existing_words)) / max(len(item_words), len(existing_words))
                            if similarity > 0.7:  # 70% similarity threshold
                                is_similar = True
                                break
                        if not is_similar:
                            final_items.append(item)
                    
                    combined[key] = final_items
                else:
                    combined[key] = ["No relevant information found"]
            
            # Clean up actionable_insights
            if not combined["actionable_insights"]:
                from backend.models.schemas import ActionableInsight
                combined["actionable_insights"] = [ActionableInsight(
                    action="No relevant information found",
                    assigned_to="TBD",
                    timeline="TBD"
                )]
            
            # Clean up string fields
            for key in ["competitor_mentions", "recommendations", "call_engagement", "sentiment_analysis"]:
                if not combined[key] or not combined[key].strip():
                    combined[key] = "No relevant information found"
            
            # Ensure effectiveness score is valid
            if not combined["agent_effectiveness_score"] or combined["agent_effectiveness_score"] == "0":
                combined["agent_effectiveness_score"] = "0"
            
            return SalesAnalysisResult(**combined)
            
        except Exception as e:
            logger.error(f"Error combining chunk results: {str(e)}")
            return self._get_basic_analysis_result("")

    async def analyze_conversation(self, transcript: str, deepgram_analysis: Optional[Dict[str, Any]] = None) -> SalesAnalysisResult:
        """
        Analyze a sales conversation transcript with optional Deepgram analysis.
        
        Args:
            transcript: The conversation transcript to analyze
            deepgram_analysis: Optional Deepgram analysis results
            
        Returns:
            Structured analysis results
        """
        try:
            logger.info("Starting sales conversation analysis")
            
            if not transcript or transcript.strip() == "":
                raise ValueError("Cannot analyze empty transcript")
            
            # Enhance transcript with Deepgram insights if available
            enhanced_transcript = self._enhance_transcript_with_deepgram(transcript, deepgram_analysis)
            
            # Check if transcript is too long and needs chunking
            if len(enhanced_transcript) > 10000:  # Rough estimate for token limit
                logger.info(f"Transcript is long ({len(enhanced_transcript)} chars), using chunked analysis")
                return await self._analyze_chunked_conversation(enhanced_transcript, deepgram_analysis)
            
            if LANGGRAPH_AVAILABLE and self.graph:
                # Use LangGraph workflow
                initial_state = {
                    "transcript": enhanced_transcript,
                    "analysis_result": {},
                    "messages": []
                }
                
                result = await asyncio.to_thread(self.graph.invoke, initial_state)
                analysis_data = result["analysis_result"]
                
            else:
                # Fallback to direct OpenAI API call
                analysis_data = await self._fallback_analysis(enhanced_transcript)
            
            # Ensure normalized structure and types
            if not isinstance(analysis_data, dict):
                analysis_data = {}
            analysis_data = self._structure_analysis_result(analysis_data)

            # Normalize actionable_insights
            raw_insights = analysis_data.get("actionable_insights") or []
            if not isinstance(raw_insights, list):
                raw_insights = []
            actionable_insights = []
            for insight in raw_insights:
                try:
                    if isinstance(insight, dict):
                        actionable_insights.append(ActionableInsight(**insight))
                    elif isinstance(insight, str):
                        actionable_insights.append(ActionableInsight(action=insight, assigned_to="TBD", timeline="TBD"))
                except Exception:
                    continue
            if not actionable_insights:
                actionable_insights = [ActionableInsight(action="No relevant information found", assigned_to="TBD", timeline="TBD")]
            
            # Process Deepgram analysis if available
            deepgram_analysis_model = None
            if deepgram_analysis:
                logger.info(f"Processing Deepgram analysis with monologue data: {deepgram_analysis.get('monologue_analysis')}")
                deepgram_analysis_model = self._process_deepgram_analysis(deepgram_analysis)
            
            # Log the analysis data before processing
            logger.info(f"Analysis data before coercion - sales_opportunities: {analysis_data.get('sales_opportunities')}, agent_effectiveness_score: {analysis_data.get('agent_effectiveness_score')}")
            logger.info(f"Analysis data - sentiment_analysis: {analysis_data.get('sentiment_analysis')}")
            logger.info(f"Analysis data - call_engagement: {analysis_data.get('call_engagement')}")
            logger.info(f"Analysis data - recommendations: {analysis_data.get('recommendations')}")
            logger.info(f"Analysis data keys: {list(analysis_data.keys())}")
            
            # Coerce scalar fields to strings and ensure lists are lists
            analysis_result = SalesAnalysisResult(
                sentiment_analysis=str(analysis_data.get("sentiment_analysis", "No relevant information found")),
                key_phrases=list(analysis_data.get("key_phrases", [])) or ["No relevant information found"],
                customer_pain_points=list(analysis_data.get("customer_pain_points", [])) or ["No relevant information found"],
                agent_effectiveness_score=str(analysis_data.get("agent_effectiveness_score", "0")),
                sales_opportunities=list(analysis_data.get("sales_opportunities", [])) or ["No relevant information found"],
                competitor_mentions=str(analysis_data.get("competitor_mentions", "No relevant information found")),
                call_engagement=str(analysis_data.get("call_engagement", "No relevant information found")),
                recommendations=str(analysis_data.get("recommendations", "No relevant information found")),
                actionable_insights=actionable_insights,
                deepgram_analysis=deepgram_analysis_model
            )
            
            logger.info("Sales conversation analysis completed successfully")
            return analysis_result
            
        except Exception as e:
            logger.error(f"Error during sales conversation analysis: {str(e)}")
            raise
    
    async def _fallback_analysis(self, transcript: str) -> Dict[str, Any]:
        """Fallback analysis using direct OpenAI API call."""
        try:
            from openai import AsyncOpenAI
            
            client = AsyncOpenAI(api_key=settings.openai_api_key)
            
            analysis_prompt = self._get_analysis_prompt()
            full_prompt = f"{analysis_prompt}\n\nHere is the transcription for analysis:\n\n{transcript}"
            
            response = await client.chat.completions.create(
                model=settings.openai_model,
                messages=[{"role": "user", "content": full_prompt}],
                temperature=settings.temperature
            )
            
            content = response.choices[0].message.content
            if not content or content.strip() == "":
                logger.error("OpenAI returned empty response")
                return self._get_fallback_result()
            
            # Extract JSON from response (handle markdown formatting)
            content = content.strip()
            
            # Try to find JSON in markdown code blocks
            if "```json" in content:
                start = content.find("```json") + 7
                end = content.find("```", start)
                if end != -1:
                    content = content[start:end].strip()
            elif "```" in content:
                start = content.find("```") + 3
                end = content.find("```", start)
                if end != -1:
                    content = content[start:end].strip()
            
            analysis_json = json.loads(content)
            return self._structure_analysis_result(analysis_json)
            
        except Exception as e:
            logger.error(f"Fallback analysis failed: {str(e)}")
            return self._get_fallback_result()
    
    def _process_deepgram_analysis(self, deepgram_data: Dict[str, Any]) -> DeepgramAnalysis:
        """
        Process Deepgram analysis data into structured models.
        
        Args:
            deepgram_data: Raw Deepgram analysis data
            
        Returns:
            Structured DeepgramAnalysis model
        """
        try:
            # Process speaker segments
            speakers = []
            for speaker_data in deepgram_data.get("speakers", []):
                speakers.append(SpeakerSegment(
                    speaker=speaker_data.get("speaker", 0),
                    start=speaker_data.get("start", 0.0),
                    end=speaker_data.get("end", 0.0),
                    text=speaker_data.get("text", ""),
                    confidence=speaker_data.get("confidence", 0.0)
                ))
            
            # Process topics
            topics = []
            for topic_data in deepgram_data.get("topics", []):
                topics.append(TopicDetection(
                    topic=topic_data.get("topic", ""),
                    confidence=topic_data.get("confidence", 0.0),
                    text=topic_data.get("text", "")
                ))
            
            # Process intents
            intents = []
            for intent_data in deepgram_data.get("intents", []):
                intents.append(IntentRecognition(
                    intent=intent_data.get("intent", ""),
                    confidence=intent_data.get("confidence", 0.0),
                    text=intent_data.get("text", "")
                ))
            
            # Process entities
            entities = []
            for entity_data in deepgram_data.get("entities", []):
                entities.append(EntityDetection(
                    entity=entity_data.get("entity", ""),
                    type=entity_data.get("type", ""),
                    confidence=entity_data.get("confidence", 0.0),
                    text=entity_data.get("text", "")
                ))
            
            # Process sentiment
            sentiment = None
            sentiment_data = deepgram_data.get("sentiment")
            if sentiment_data:
                sentiment = SentimentAnalysis(
                    overall=sentiment_data.get("overall", "neutral"),
                    confidence=sentiment_data.get("confidence", 0.0),
                    breakdown=sentiment_data.get("breakdown")
                )
            
            # Process paragraphs
            paragraphs = []
            for para_data in deepgram_data.get("paragraphs", []):
                paragraphs.append(ParagraphSegment(
                    text=para_data.get("text", ""),
                    start=para_data.get("start", 0.0),
                    end=para_data.get("end", 0.0),
                    speaker=para_data.get("speaker", 0)
                ))
            
            return DeepgramAnalysis(
                transcript=deepgram_data.get("transcript", ""),
                speakers=speakers,
                summary=deepgram_data.get("summary"),
                topics=topics,
                intents=intents,
                entities=entities,
                sentiment=sentiment,
                paragraphs=paragraphs,
                monologue_analysis=deepgram_data.get("monologue_analysis"),
                metadata=deepgram_data.get("metadata", {})
            )
            
        except Exception as e:
            logger.error(f"Error processing Deepgram analysis: {str(e)}")
            # Return empty analysis on error
            return DeepgramAnalysis(
                transcript=deepgram_data.get("transcript", ""),
                speakers=[],
                summary=None,
                topics=[],
                intents=[],
                entities=[],
                sentiment=None,
                paragraphs=[],
                monologue_analysis=None,
                metadata={}
            )

